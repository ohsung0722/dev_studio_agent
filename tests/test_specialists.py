import json
import unittest
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.tools import tool

from nodes.specialists import build_specialists
from storage import STATE_PATH, reset_data


@tool
def search_documents(query: str) -> str:
    """문서를 검색한다."""
    return json.dumps({"evidence": [{"text": query, "source": "qa_rules.pdf", "page": 1}]})


class FakeModel(BaseChatModel):
    """첫 호출은 연결된 첫 도구를 부르고, 도구 결과를 받으면 보고서를 쓴다."""
    calls: Any = None  # list로 선언하면 Pydantic이 복사해 기록이 테스트에 전달되지 않는다.
    tool_names: list = []

    @property
    def _llm_type(self):
        return "fake"

    def bind_tools(self, tools, **kwargs):
        names = [getattr(item, "name", None) or item.__name__ for item in tools]
        return FakeModel(calls=self.calls, tool_names=names)

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.calls.append((self.tool_names, messages))
        if isinstance(messages[-1], ToolMessage):
            message = AIMessage(content=f"보고서: {messages[-1].text}")
        else:
            args = {"list_issues": {"project_id": "PROJ-001"}, "search_documents": {"query": "잠긴 계정"}}
            name = self.tool_names[0]
            message = AIMessage(content="", tool_calls=[{"name": name, "args": args[name], "id": "1"}])
        return ChatResult(generations=[ChatGeneration(message=message)])


class BuildSpecialistsTest(unittest.TestCase):
    def setUp(self):
        reset_data()
        self.calls = []
        self.experts = build_specialists(FakeModel(calls=self.calls), search_documents)

    def test_returns_two_functions_in_tuple(self):
        self.assertIsInstance(self.experts, tuple)
        self.assertEqual(len(self.experts), 2)

    def test_each_role_gets_only_its_tools_and_prompt(self):
        for expert in self.experts:
            expert("요청")
        (tools_a, messages_a), (tools_b, messages_b) = self.calls[0], self.calls[2]
        self.assertEqual(tools_a, ["list_issues", "search_documents"])
        self.assertEqual(tools_b, ["search_documents"])
        self.assertIn("요구사항 담당", messages_a[0].text)
        self.assertIn("QA 담당", messages_b[0].text)
        self.assertEqual(messages_a[1].text, "요청")

    def test_report_is_final_text_after_tool_result(self):
        before = STATE_PATH.read_bytes()
        report_a, report_b = (expert("요청") for expert in self.experts)
        self.assertTrue(report_a.startswith("보고서: "))
        self.assertIn("ISSUE-001", report_a)
        self.assertIn("qa_rules.pdf", report_b)
        self.assertEqual(STATE_PATH.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
