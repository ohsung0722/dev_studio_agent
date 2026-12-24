import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from langchain_core.documents import Document
from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_core.runnables import RunnableLambda
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from rag import build_index, build_search_tool, hybrid_search, load_chunks, rerank


def write_pdf(path, pages):
    """documents/는 저장소에 없으므로 페이지별 영문 텍스트로 테스트용 PDF를 만든다."""
    writer = PdfWriter()
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
    })
    for text in pages:
        page = writer.add_blank_page(width=600, height=800)
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): font}),
        })
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 10 Tf 10 700 Td ({text}) Tj ET".encode("ascii"))
        page[NameObject("/Contents")] = writer._add_object(stream)
    writer.write(path)


class RagTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.directory = Path(folder.name)
        # 첫 페이지는 여러 청크로 나뉠 만큼 길게 만든다.
        write_pdf(self.directory / "a.pdf", ["alpha " * 300, "beta"])
        write_pdf(self.directory / "b.pdf", ["gamma"])

    def test_source_is_file_name(self):
        self.assertEqual({c.metadata["source"] for c in load_chunks(self.directory)}, {"a.pdf", "b.pdf"})

    def test_page_starts_at_one(self):
        pages = {(c.metadata["source"], c.metadata["page"]) for c in load_chunks(self.directory)}
        self.assertEqual(pages, {("a.pdf", 1), ("a.pdf", 2), ("b.pdf", 1)})

    def test_long_page_is_split_with_unique_chunk_ids(self):
        chunks = load_chunks(self.directory)
        self.assertGreater(len(chunks), 3)
        self.assertEqual(len({c.metadata["chunk_id"] for c in chunks}), len(chunks))

    def test_chunk_never_mixes_pages(self):
        words = {("a.pdf", 1): "alpha", ("a.pdf", 2): "beta", ("b.pdf", 1): "gamma"}
        for chunk in load_chunks(self.directory):
            expected = words[chunk.metadata["source"], chunk.metadata["page"]]
            self.assertEqual(set(chunk.page_content.split()), {expected})

    def test_index_registers_same_chunks_in_chroma_and_bm25(self):
        vector, keyword = build_index(self.directory, DeterministicFakeEmbedding(size=8))
        self.addCleanup(vector.vectorstore.delete_collection)
        expected = {c.metadata["chunk_id"] for c in load_chunks(self.directory)}
        self.assertEqual(set(vector.vectorstore.get()["ids"]), expected)
        self.assertEqual({d.metadata["chunk_id"] for d in keyword.docs}, expected)


def ranked(*chunk_ids):
    """질문과 무관하게 정해진 순위로 청크를 돌려주는 검색기."""
    return RunnableLambda(lambda query: [
        Document(page_content=chunk_id, metadata={"chunk_id": chunk_id}) for chunk_id in chunk_ids
    ])


def found_ids(vector, keyword):
    return [doc.metadata["chunk_id"] for doc in hybrid_search("질문", vector, keyword)]


class HybridSearchTest(unittest.TestCase):
    def test_same_chunk_is_returned_once(self):
        self.assertEqual(found_ids(ranked("a", "b"), ranked("a", "b")), ["a", "b"])

    def test_chunk_found_by_both_beats_single_top_hit(self):
        self.assertEqual(found_ids(ranked("a", "both"), ranked("b", "both"))[0], "both")

    def test_higher_rank_comes_first(self):
        self.assertEqual(found_ids(ranked("a", "b", "c"), ranked("c", "a")), ["a", "c", "b"])

    def test_chunk_found_by_one_retriever_is_kept(self):
        self.assertEqual(found_ids(ranked("a"), ranked()), ["a"])
        self.assertEqual(found_ids(ranked(), ranked("b")), ["b"])


class FakeRanker:
    """모델을 내려받지 않도록 본문별로 정해진 점수를 돌려준다."""

    def __init__(self, scores):
        self.scores = scores

    def score(self, pairs):
        self.pairs = pairs
        return [self.scores[text] for _, text in pairs]


class RerankTest(unittest.TestCase):
    def setUp(self):
        self.candidates = [
            Document(page_content=text, metadata={"source": "a.pdf", "page": page, "chunk_id": text})
            for page, text in enumerate(["low", "top", "mid", "last"], start=1)
        ]
        self.ranker = FakeRanker({"low": 0.2, "top": 0.9, "mid": 0.5, "last": 0.1})

    def test_scores_question_with_each_chunk_text(self):
        rerank("질문", self.candidates, self.ranker)
        self.assertEqual([tuple(pair) for pair in self.ranker.pairs],
                         [("질문", "low"), ("질문", "top"), ("질문", "mid"), ("질문", "last")])

    def test_default_returns_top_three_by_score(self):
        evidence = rerank("질문", self.candidates, self.ranker)
        self.assertEqual([item["text"] for item in evidence], ["top", "mid", "low"])

    def test_limit_caps_evidence(self):
        self.assertEqual(len(rerank("질문", self.candidates, self.ranker, limit=1)), 1)

    def test_evidence_has_text_source_and_page(self):
        evidence = rerank("질문", self.candidates, self.ranker, limit=1)
        self.assertEqual(evidence, [{"text": "top", "source": "a.pdf", "page": 2}])

    def test_tied_scores_keep_candidate_order(self):
        evidence = rerank("질문", self.candidates, FakeRanker(dict.fromkeys(["low", "top", "mid", "last"], 0.5)))
        self.assertEqual([item["text"] for item in evidence], ["low", "top", "mid"])


class SearchToolTest(unittest.TestCase):
    def setUp(self):
        doc = Document(page_content="잠긴 계정", metadata={"source": "a.pdf", "page": 3, "chunk_id": "a"})
        retriever = RunnableLambda(lambda query: [doc])
        self.build_index = self.replace("rag.build_index", return_value=(retriever, retriever))
        self.load_ranker = self.replace("rag.HuggingFaceCrossEncoder", return_value=FakeRanker({"잠긴 계정": 0.9}))
        # 검색 판정은 Q5 범위라 항상 근거를 찾은 것으로 둔다.
        self.replace("search_flow.route_search", new=lambda state: "found")
        self.reviewed = []
        self.search = build_search_tool(self.review)

    def replace(self, target, **options):
        patcher = patch(target, **options)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def review(self, question, query, evidence):
        self.reviewed.append((question, query))
        return {"relevant": True, "rewrite": ""}

    def test_returns_search_result_as_json(self):
        result = self.search.invoke({"query": "잠금"})
        self.assertIn("잠긴 계정", result)  # 한글을 \u로 바꾸지 않는다.
        self.assertEqual(json.loads(result), {
            "status": "found", "rewrites": 0,
            "evidence": [{"text": "잠긴 계정", "source": "a.pdf", "page": 3}],
        })

    def test_starts_with_query_as_original_question(self):
        self.search.invoke({"query": "잠금"})
        self.assertEqual(self.reviewed, [("잠금", "잠금")])

    def test_index_and_ranker_are_built_once(self):
        self.search.invoke({"query": "잠금"})
        self.search.invoke({"query": "세션"})
        self.build_index.assert_called_once()
        self.load_ranker.assert_called_once()


if __name__ == "__main__":
    unittest.main()
