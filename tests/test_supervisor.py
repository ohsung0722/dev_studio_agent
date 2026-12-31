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


if __name__ == "__main__":
    unittest.main()
