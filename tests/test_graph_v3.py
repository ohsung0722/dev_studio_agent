import unittest
from unittest.mock import Mock, patch

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore
from langgraph.types import Command, interrupt

from graph_v3 import build_graph

CONFIG = {"configurable": {"thread_id": "t1"}}


# Q4·Q5 노드가 구현되기 전에도 연결을 확인하기 위한 가짜 노드
def fake_load_preference(state):
    return {"preference": "안전 우선"}


def fake_request_approval(state):
    return {"decision": interrupt(state["proposal"])}


def fake_execute_approved(state):
    return {"result": "실행"}


class BuildGraphTest(unittest.TestCase):
    def setUp(self):
        fakes = patch.multiple("graph_v3", load_preference=fake_load_preference,
                               request_approval=fake_request_approval,
                               execute_approved=fake_execute_approved)
        fakes.start()
        self.addCleanup(fakes.stop)
        self.context = {
            "experts": (Mock(return_value="A 보고서"), Mock(return_value="B 보고서")),
            "supervisor": Mock(return_value={"summary": "제안", "option_id": "hold"}),
        }
        self.store = InMemoryStore()
        self.graph = build_graph(InMemorySaver(), self.store)

    def send(self, payload):
        """그래프를 실행하고 지나간 노드 이름을 순서대로 반환한다."""
        visited = []
        for update in self.graph.stream(payload, CONFIG, context=self.context, stream_mode="updates"):
            visited.extend(update)
        return visited

    def test_runs_in_order_and_waits_for_approval(self):
        visited = self.send({"request": "요청"})
        self.assertEqual(visited, ["load_preference", "report_a", "report_b", "summarize", "__interrupt__"])
        self.assertEqual(self.graph.get_state(CONFIG).next, ("request_approval",))

    def test_approve_executes(self):
        self.send({"request": "요청"})
        self.assertEqual(self.send(Command(resume="approve")), ["request_approval", "execute_approved"])
        self.assertEqual(self.graph.get_state(CONFIG).next, ())

    def test_reject_does_not_execute(self):
        self.send({"request": "요청"})
        self.assertEqual(self.send(Command(resume="reject")), ["request_approval", "reject_change"])
        self.assertEqual(self.graph.get_state(CONFIG).next, ())

    def test_again_waits_for_approval_again(self):
        self.send({"request": "요청"})
        self.assertEqual(self.send(Command(resume="again")), ["request_approval", "__interrupt__"])
        self.assertEqual(self.graph.get_state(CONFIG).next, ("request_approval",))

    def test_store_is_connected(self):
        self.assertIs(self.graph.store, self.store)


if __name__ == "__main__":
    unittest.main()
