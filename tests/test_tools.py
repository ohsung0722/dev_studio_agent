import unittest
from unittest.mock import patch

from storage import STATE_PATH, load_data, reset_data
from tools import create_issue, list_issues, update_issue_status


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

    def test_status_omitted_returns_every_issue_of_project(self):
        all_ids = [i["id"] for i in load_data()["issues"] if i["project_id"] == "PROJ-001"]
        self.assertEqual(ids(list_issues("PROJ-001")), all_ids)
        self.assertEqual(ids(list_issues("PROJ-001", None)), all_ids)

    def test_no_match_returns_empty_list(self):
        # 초기 데이터는 모든 상태에 이슈가 있어서, 이슈 없는 프로젝트를 넣은 데이터로 대체
        data = {"projects": [{"id": "PROJ-002", "name": "빈 프로젝트"}], "issues": []}
        with patch("tools.load_data", return_value=data):
            result = list_issues("PROJ-002", "TODO")
        self.assertEqual(result, {"ok": True, "data": {"issues": []}})

    def test_unknown_project_is_not_found(self):
        result = list_issues("PROJ-999")
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"]["code"], "NOT_FOUND")

    def test_invalid_status_is_invalid_input(self):
        result = list_issues("PROJ-001", "CANCELLED")
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"]["code"], "INVALID_INPUT")

    def test_read_only(self):
        before = STATE_PATH.read_bytes()
        list_issues("PROJ-001")
        list_issues("PROJ-001", "DONE")
        list_issues("PROJ-999")
        self.assertEqual(STATE_PATH.read_bytes(), before)


class CreateIssueTest(unittest.TestCase):
    def setUp(self):
        reset_data()

    def test_dn3_creates_todo_issue(self):
        result = create_issue("PROJ-001", "오류 메시지 수정", "HIGH")
        self.assertTrue(result["ok"])
        self.assertEqual(result["data"], {
            "id": "ISSUE-004", "project_id": "PROJ-001",
            "title": "오류 메시지 수정", "status": "TODO", "priority": "HIGH",
        })
        issues = load_data()["issues"]
        self.assertEqual(len(issues), 4)
        self.assertEqual(issues[-1], result["data"])

    def test_new_ids_are_unique(self):
        first = create_issue("PROJ-001", "첫 번째", "LOW")["data"]["id"]
        second = create_issue("PROJ-001", "두 번째", "LOW")["data"]["id"]
        ids_ = [issue["id"] for issue in load_data()["issues"]]
        self.assertNotEqual(first, second)
        self.assertEqual(len(ids_), len(set(ids_)))

    def test_de1_unknown_project_is_not_found(self):
        before = STATE_PATH.read_bytes()
        result = create_issue("PROJ-999", "오류 메시지 수정", "HIGH")
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"]["code"], "NOT_FOUND")
        self.assertEqual(STATE_PATH.read_bytes(), before)

    def test_blank_title_is_invalid_input(self):
        before = STATE_PATH.read_bytes()
        for title in ("", "   "):
            result = create_issue("PROJ-001", title, "HIGH")
            self.assertEqual(result["error"]["code"], "INVALID_INPUT")
        self.assertEqual(STATE_PATH.read_bytes(), before)

    def test_invalid_priority_is_invalid_input(self):
        before = STATE_PATH.read_bytes()
        result = create_issue("PROJ-001", "오류 메시지 수정", "URGENT")
        self.assertEqual(result["error"]["code"], "INVALID_INPUT")
        self.assertEqual(STATE_PATH.read_bytes(), before)

    def test_only_low_medium_high_allowed(self):
        for priority in ("LOW", "MEDIUM", "HIGH"):
            result = create_issue("PROJ-001", "우선순위 확인", priority)
            self.assertTrue(result["ok"], priority)
            self.assertEqual(result["data"]["priority"], priority)
        result = create_issue("PROJ-001", "우선순위 확인", "high")
        self.assertEqual(result["error"]["code"], "INVALID_INPUT")


def statuses():
    return {issue["id"]: issue["status"] for issue in load_data()["issues"]}


class UpdateIssueStatusTest(unittest.TestCase):
    def setUp(self):
        reset_data()

    def assert_failed_without_change(self, result, code):
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"]["code"], code)
        self.assertEqual(STATE_PATH.read_bytes(), self.before)

    def test_dn4_todo_to_in_progress(self):
        result = update_issue_status("ISSUE-001", "IN_PROGRESS")
        self.assertEqual(result, {"ok": True, "data": {
            "issue_id": "ISSUE-001", "previous_status": "TODO", "new_status": "IN_PROGRESS",
        }})
        self.assertEqual(statuses(), {
            "ISSUE-001": "IN_PROGRESS", "ISSUE-002": "IN_PROGRESS", "ISSUE-003": "DONE",
        })

    def test_dn5_in_progress_to_done(self):
        result = update_issue_status("ISSUE-002", "DONE")
        self.assertTrue(result["ok"])
        self.assertEqual(result["data"]["previous_status"], "IN_PROGRESS")
        self.assertEqual(statuses(), {
            "ISSUE-001": "TODO", "ISSUE-002": "DONE", "ISSUE-003": "DONE",
        })

    def test_de2_unknown_status_is_invalid_input(self):
        self.before = STATE_PATH.read_bytes()
        result = update_issue_status("ISSUE-001", "CANCELLED")
        self.assert_failed_without_change(result, "INVALID_INPUT")

    def test_de3_skip_is_invalid_transition(self):
        self.before = STATE_PATH.read_bytes()
        result = update_issue_status("ISSUE-001", "DONE")
        self.assert_failed_without_change(result, "INVALID_TRANSITION")

    def test_backward_is_invalid_transition(self):
        self.before = STATE_PATH.read_bytes()
        for issue_id, status in (("ISSUE-003", "IN_PROGRESS"), ("ISSUE-003", "TODO"), ("ISSUE-002", "TODO")):
            result = update_issue_status(issue_id, status)
            self.assert_failed_without_change(result, "INVALID_TRANSITION")

    def test_unknown_issue_is_not_found(self):
        self.before = STATE_PATH.read_bytes()
        result = update_issue_status("ISSUE-999", "IN_PROGRESS")
        self.assert_failed_without_change(result, "NOT_FOUND")

    def test_same_status_succeeds_without_change(self):
        before = STATE_PATH.read_bytes()
        result = update_issue_status("ISSUE-003", "DONE")
        self.assertEqual(result, {"ok": True, "data": {
            "issue_id": "ISSUE-003", "previous_status": "DONE", "new_status": "DONE",
        }})
        self.assertEqual(STATE_PATH.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
