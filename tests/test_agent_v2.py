import json
import unittest
from unittest.mock import patch

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool

from agent_v2 import PROMPT, build_workflow, check_answer, route_review
from storage import load_data, reset_data
from tests.test_agent import call, fake


@tool
def search_documents(query: str) -> str:
    """문서를 검색한다."""
    return '{"status": "found", "evidence": []}'


def run(model, request):
    workflow = build_workflow(model, None, search_documents)
    return workflow.invoke({"question": request, "messages": [HumanMessage(content=request)]})


class WorkflowTest(unittest.TestCase):
    def setUp(self):
        reset_data()
        # 경로만 확인하도록 답안 검증은 항상 통과한 것으로 둔다.
        patcher = patch("agent_v2.check_answer", return_value={"supported": True, "feedback": ""})
        self.check_answer = patcher.start()
        self.addCleanup(patcher.stop)

    def test_binds_domain_and_document_tools(self):
        model = fake()
        build_workflow(model, None, search_documents)
        self.assertEqual(model.bound_tools,
                         ["list_issues", "create_issue", "update_issue_status", "search_documents"])

    def test_disables_parallel_tool_calls(self):
        model = fake()
        build_workflow(model, None, search_documents)
        self.assertEqual(model.bind_options, {"parallel_tool_calls": False})

    def test_sends_system_prompt_first(self):
        model = fake(AIMessage(content="안녕하세요"))
        run(model, "안녕")
        first = model.received[0][0]
        self.assertIsInstance(first, SystemMessage)
        self.assertEqual(first.content, PROMPT)

    def test_finishes_without_tool_calls(self):
        result = run(fake(AIMessage(content="이슈 ID를 알려주세요.")), "이슈 상태 바꿔줘")
        self.assertEqual(result["answer"], "이슈 ID를 알려주세요.")
        self.check_answer.assert_not_called()

    def test_domain_tool_answer_skips_validation(self):
        model = fake(call("update_issue_status", issue_id="ISSUE-001", new_status="IN_PROGRESS"),
                     AIMessage(content="변경했습니다."))
        result = run(model, "ISSUE-001 진행 중으로 바꿔줘")
        self.assertIsInstance(model.received[1][-1], ToolMessage)
        self.assertEqual(result["answer"], "변경했습니다.")
        self.assertEqual(load_data()["issues"][0]["status"], "IN_PROGRESS")
        self.check_answer.assert_not_called()

    def test_document_answer_is_validated(self):
        result = run(fake(call("search_documents", query="잠금"), AIMessage(content="거절합니다.")), "잠긴 계정은?")
        self.assertEqual(result["draft"], "거절합니다.")
        self.check_answer.assert_called_once()

    def test_domain_call_after_search_still_validates(self):
        model = fake(call("search_documents", query="잠금"), call("list_issues", project_id="PROJ-001"),
                     AIMessage(content="ISSUE-001은 TODO입니다."))
        result = run(model, "ISSUE-001 상태와 로그인 요건은?")
        self.assertEqual(result["draft"], "ISSUE-001은 TODO입니다.")
        self.check_answer.assert_called_once()


EVIDENCE = json.dumps({"status": "found", "rewrites": 0, "evidence": [
    {"text": "잠긴 계정은 거절한다.", "source": "a.pdf", "page": 3},
]}, ensure_ascii=False)
NO_EVIDENCE = json.dumps({"status": "insufficient", "rewrites": 1, "evidence": []})


class FakeReviewer:
    """정해진 판정을 순서대로 돌려주고 받은 메시지를 기록한다."""

    def __init__(self, *judgments):
        self.judgments = iter(judgments)
        self.received = []

    def invoke(self, messages):
        self.received.append(messages)
        return next(self.judgments)


def passed():
    return {"supported": True, "feedback": ""}


class CheckAnswerTest(unittest.TestCase):
    def check(self, draft, *judgments, content=EVIDENCE):
        self.reviewer = FakeReviewer(*judgments)
        message = ToolMessage(content=content, name="search_documents", tool_call_id="1")
        return check_answer({"question": "잠긴 계정은?", "draft": draft, "messages": [message]}, self.reviewer)

    def test_supported_answer_passes(self):
        self.assertTrue(self.check("거절합니다. [a.pdf p.3]", passed())["supported"])

    def test_reviewer_sees_question_answer_and_tool_results(self):
        self.check("거절합니다. [a.pdf p.3]", passed())
        payload = json.loads(self.reviewer.received[0][-1].content)
        self.assertEqual(payload["question"], "잠긴 계정은?")
        self.assertEqual(payload["answer"], "거절합니다. [a.pdf p.3]")
        self.assertEqual(payload["tool_results"], [{"tool": "search_documents", "content": EVIDENCE}])

    def test_unsupported_answer_returns_reviewer_feedback(self):
        result = self.check("허용합니다. [a.pdf p.3]", {"supported": False, "feedback": "근거와 반대입니다."})
        self.assertEqual(result, {"supported": False, "feedback": "근거와 반대입니다."})

    def test_wrong_page_fails_with_citation_in_feedback(self):
        result = self.check("거절합니다. [a.pdf p.3][a.pdf p.9]", passed())
        self.assertFalse(result["supported"])
        self.assertIn("[a.pdf p.9]", result["feedback"])

    def test_missing_citation_fails(self):
        result = self.check("거절합니다.", passed())
        self.assertFalse(result["supported"])
        self.assertTrue(result["feedback"])

    def test_answer_without_evidence_fails(self):
        self.assertFalse(self.check("확인할 수 없습니다.", passed(), content=NO_EVIDENCE)["supported"])


class RouteReviewTest(unittest.TestCase):
    def test_supported_finishes(self):
        self.assertEqual(route_review({"supported": True, "revisions": 1}), "finish")

    def test_first_failure_revises(self):
        self.assertEqual(route_review({"supported": False, "revisions": 0}), "revise")

    def test_second_failure_is_unverified(self):
        self.assertEqual(route_review({"supported": False, "revisions": 1}), "unverified")


class ReflectionTest(unittest.TestCase):
    def run_with(self, *drafts):
        """문서를 한 번 검색한 뒤 초안을 차례로 답하고, 도구 실행 횟수를 센다."""
        self.searches = 0

        @tool
        def search_documents(query: str) -> str:
            """문서를 검색한다."""
            self.searches += 1
            return EVIDENCE

        self.model = fake(call("search_documents", query="잠금"), *(AIMessage(content=draft) for draft in drafts))
        workflow = build_workflow(self.model, FakeReviewer(passed(), passed()), search_documents)
        return workflow.invoke({"question": "잠긴 계정은?", "messages": [HumanMessage(content="잠긴 계정은?")]})

    def test_wrong_page_is_revised_then_finishes(self):
        result = self.run_with("거절합니다. [a.pdf p.9]", "거절합니다. [a.pdf p.3]")
        self.assertEqual(result["answer"], "거절합니다. [a.pdf p.3]")
        self.assertEqual(result["revisions"], 1)

    def test_revision_sees_draft_feedback_and_same_tool_results(self):
        self.run_with("거절합니다. [a.pdf p.9]", "거절합니다. [a.pdf p.3]")
        payload = json.loads(self.model.received[-1][-1].content)
        self.assertEqual(payload["draft"], "거절합니다. [a.pdf p.9]")
        self.assertIn("[a.pdf p.9]", payload["feedback"])
        self.assertEqual(payload["tool_results"], [{"tool": "search_documents", "content": EVIDENCE}])

    def test_revision_does_not_run_tools_again(self):
        self.run_with("거절합니다. [a.pdf p.9]", "거절합니다. [a.pdf p.3]")
        self.assertEqual(self.searches, 1)

    def test_second_failure_ends_unverified(self):
        result = self.run_with("거절합니다. [a.pdf p.9]", "거절합니다. [a.pdf p.8]")
        self.assertIn("검증하지 못했습니다", result["answer"])
        self.assertEqual(len(self.model.received), 3)


if __name__ == "__main__":
    unittest.main()
