from storage import load_data, save_data
from constants import STATUSES, PRIORITIES


def _success(**data):
    return {"ok": True, "data": data}


def _failure(code, message):
    return {"ok": False, "error": {"code": code, "message": message}}


def _find(records, record_id):
    return next((record for record in records if record["id"] == record_id), None)


def _valid_text(value):
    return isinstance(value, str) and bool(value.strip())


def _next_id(records, prefix):
    used = {record["id"] for record in records}
    number = 1
    while f"{prefix}-{number:03d}" in used:
        number += 1
    return f"{prefix}-{number:03d}"


def list_issues(project_id: str, status: str | None = None) -> dict:
    """프로젝트의 이슈 목록을 조회하며 상태를 선택해 필터링할 수 있다."""
    
    if status is not None and status not in STATUSES:
        return _failure("INVALID_INPUT", f"상태는 {', '.join(STATUSES)} 중 하나여야 합니다: {status}")
    
    data = load_data()

    if _find(data["projects"], project_id) is None:
        return _failure("NOT_FOUND", f"프로젝트를 찾을 수 없습니다: {project_id}")
    
    issues = []
    for issue in data["issues"]:
        if issue["project_id"] == project_id and (status is None or issue["status"] == status):
            filtered_issue = {
                "id": issue["id"],
                "title": issue["title"],
                "status": issue["status"],
                "priority": issue["priority"],
            }
            issues.append(filtered_issue)
    
    return _success(issues=issues)


def create_issue(project_id: str, title: str, priority: str) -> dict:
    """프로젝트에 TODO 이슈를 등록한다. 우선순위는 LOW, MEDIUM, HIGH다."""
    if not _valid_text(title):
        return _failure("INVALID_INPUT", "제목을 입력하세요.")
    
    if priority not in PRIORITIES:
        return _failure("INVALID_INPUT", f"우선순위는 {', '.join(PRIORITIES)} 중 하나여야 합니다: {priority}")

    data = load_data()

    if _find(data["projects"], project_id) is None:
        return _failure("NOT_FOUND", f"프로젝트를 찾을 수 없습니다: {project_id}")

    issue = {
        "id": _next_id(data["issues"], "ISSUE"),
        "project_id": project_id,
        "title": title.strip(),
        "status": "TODO",
        "priority": priority,
    }
    data["issues"].append(issue)
    save_data(data)

    return _success(**issue)


def update_issue_status(issue_id: str, new_status: str) -> dict:
    """이슈 상태를 TODO에서 IN_PROGRESS, IN_PROGRESS에서 DONE으로 진행한다."""
    # TODO(Q3): 순방향 인접 전이인지 검증하고 해당 이슈만 변경한다.
    raise NotImplementedError("update_issue_status 구현 필요")


DOMAIN_TOOLS = (list_issues, create_issue, update_issue_status)
