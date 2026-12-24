import unittest

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from agent import SYSTEM_PROMPT, build_agent
from storage import reset_data


class FakeModel(GenericFakeChatModel):
    """정해진 응답을 순서대로 돌려주는 가짜 모델 (API 호출 없음)."""

    received: list = []
    bound_tools: list = []
    bind_options: dict = {}

    def bind_tools(self, tools, **kwargs):
        self.bound_tools = [t.name for t in tools]
        self.bind_options = kwargs
        return self

    def _generate(self, messages, *args, **kwargs):
        self.received.append(messages)
        return super()._generate(messages, *args, **kwargs)


def fake(*responses):
    return FakeModel(messages=iter(responses), received=[])


def call(name, **args):
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": f"call-{name}"}])


def run(model, request):
    return build_agent(model).invoke({"messages": [HumanMessage(content=request)]})["messages"]


class BuildAgentTest(unittest.TestCase):
    def setUp(self):
        reset_data()

    def test_registers_three_domain_tools(self):
        model = fake(AIMessage(content="안녕하세요"))
        build_agent(model)
        self.assertEqual(model.bound_tools, ["list_issues", "create_issue", "update_issue_status"])

    def test_ends_without_tool_calls(self):
        model = fake(AIMessage(content="이슈 ID를 알려주세요."))
        messages = run(model, "이슈 상태 바꿔줘")
        self.assertEqual([type(m) for m in messages], [HumanMessage, AIMessage])
        self.assertEqual(len(model.received), 1)

    def test_runs_tool_then_calls_model_again(self):
        model = fake(call("list_issues", project_id="PROJ-001", status="IN_PROGRESS"),
                     AIMessage(content="ISSUE-002 하나입니다."))
        messages = run(model, "PROJ-001 진행 중 이슈 보여줘")
        self.assertEqual([type(m) for m in messages], [HumanMessage, AIMessage, ToolMessage, AIMessage])
        self.assertIn("ISSUE-002", messages[2].content)
        self.assertNotIn("ISSUE-001", messages[2].content)
        self.assertIsInstance(model.received[1][-1], ToolMessage)
        self.assertEqual(messages[-1].content, "ISSUE-002 하나입니다.")

    def test_tool_failure_is_passed_to_model(self):
        model = fake(call("update_issue_status", issue_id="ISSUE-001", new_status="DONE"),
                     AIMessage(content="TODO에서 DONE으로 바로 바꿀 수 없습니다."))
        messages = run(model, "ISSUE-001 완료로 바꿔줘")
        self.assertIn("INVALID_TRANSITION", messages[2].content)
        self.assertEqual(len(model.received), 2)

    def test_sends_system_prompt_first(self):
        model = fake(AIMessage(content="안녕하세요"))
        run(model, "안녕")
        first = model.received[0][0]
        self.assertIsInstance(first, SystemMessage)
        self.assertEqual(first.content, SYSTEM_PROMPT)


if __name__ == "__main__":
    unittest.main()
