import unittest

from search_flow import build_search_graph

EVIDENCE = [{"text": "잠긴 계정", "source": "a.pdf", "page": 3}]


def judge(relevant, rewrite=""):
    return {"relevant": relevant, "rewrite": rewrite}


class SearchGraphTest(unittest.TestCase):
    def search(self, *judgments, evidence=EVIDENCE):
        """정해진 판정을 순서대로 돌려주고, 검색기에 들어온 검색어를 기록한다."""
        self.queries = []
        self.originals = []
        judgments = iter(judgments)

        def retrieve(query):
            self.queries.append(query)
            return evidence

        def review(original, query, found):
            self.originals.append(original)
            return next(judgments)

        graph = build_search_graph(retrieve, review)
        return graph.invoke({"original": "락 걸린 유저", "query": "락 걸린 유저", "rewrites": 0})["result"]

    def test_relevant_evidence_is_found_without_rewrite(self):
        result = self.search(judge(True))
        self.assertEqual(result, {"status": "found", "evidence": EVIDENCE, "rewrites": 0})
        self.assertEqual(self.queries, ["락 걸린 유저"])

    def test_second_search_uses_rewritten_query(self):
        result = self.search(judge(False, "잠긴 계정"), judge(True))
        self.assertEqual(result, {"status": "found", "evidence": EVIDENCE, "rewrites": 1})
        self.assertEqual(self.queries, ["락 걸린 유저", "잠긴 계정"])

    def test_rewritten_search_is_judged_by_original_question(self):
        self.search(judge(False, "잠긴 계정"), judge(True))
        self.assertEqual(self.originals, ["락 걸린 유저", "락 걸린 유저"])

    def test_same_query_stops(self):
        result = self.search(judge(False, " 락 걸린 유저 "))
        self.assertEqual(result, {"status": "insufficient", "evidence": [], "rewrites": 0})
        self.assertEqual(len(self.queries), 1)

    def test_empty_query_stops(self):
        self.assertEqual(self.search(judge(False, " "))["status"], "insufficient")
        self.assertEqual(len(self.queries), 1)

    def test_second_failure_stops(self):
        result = self.search(judge(False, "잠긴 계정"), judge(False, "계정 잠금"))
        self.assertEqual(result, {"status": "insufficient", "evidence": [], "rewrites": 1})
        self.assertEqual(len(self.queries), 2)

    def test_relevant_without_evidence_is_not_found(self):
        self.assertEqual(self.search(judge(True), evidence=[])["status"], "insufficient")


if __name__ == "__main__":
    unittest.main()
