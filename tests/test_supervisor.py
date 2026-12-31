import json
import unittest
from unittest.mock import Mock

from langgraph.runtime import Runtime

from domain import SCENARIO
from nodes.supervisor import summarize

STATE = {"expert_a": "A 보고서", "expert_b": "B 보고서", "preference": "안전 우선"}


class SummarizeTest(unittest.TestCase):
    def setUp(self):
        self.supervisor = Mock(return_value={"summary": "보류를 제안", "option_id": "hold"})
        self.runtime = Runtime(context={"supervisor": self.supervisor})

    def test_sends_materials_as_json(self):
        summarize(STATE, self.runtime)
        payload = json.loads(self.supervisor.call_args.args[0])
        self.assertEqual(payload, {
            "event": SCENARIO["event"],
            "expert_a": "A 보고서",
            "expert_b": "B 보고서",
            "preference": "안전 우선",
            "options": SCENARIO["options"],
        })

    def test_allowed_option_is_kept(self):
        result = summarize(STATE, self.runtime)
        self.assertEqual(result, {"proposal": "보류를 제안", "option_id": "hold"})

    def test_unknown_option_becomes_recommended(self):
        self.supervisor.return_value = {"summary": "삭제를 제안", "option_id": "delete-all"}
        result = summarize(STATE, self.runtime)
        self.assertEqual(result, {"proposal": "삭제를 제안", "option_id": SCENARIO["recommended"]})


if __name__ == "__main__":
    unittest.main()
