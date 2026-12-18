import unittest
from unittest.mock import patch

from storage import STATE_PATH, load_data, reset_data
from tools import list_issues


def ids(result):
    return [issue["id"] for issue in result["data"]["issues"]]


class ListIssuesTest(unittest.TestCase):
    def setUp(self):
        # 매 테스트를 EVALUATION.md 초기값에서 시작 (data/state.json을 덮어씀)
        reset_data()

    def test_dn1_all_issues(self):
        result = list_issues("PROJ-001")
        self.assertTrue(result["ok"])
        self.assertEqual(ids(result), ["ISSUE-001", "ISSUE-002", "ISSUE-003"])

    def test_dn2_filter_by_status(self):
        result = list_issues("PROJ-001", "IN_PROGRESS")
        self.assertTrue(result["ok"])
        self.assertEqual(ids(result), ["ISSUE-002"])


if __name__ == "__main__":
    unittest.main()
