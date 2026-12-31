from langgraph.types import interrupt

from domain import SCENARIO, apply_approved, choose_option
from state_v3 import MissionState


def request_approval(state: MissionState):
    """제안을 보여 주고 사용자의 승인·거절·수정 응답을 받는다."""
    # 1단계: 제안을 보여 주고 멈춘다. 사용자가 응답하면 그 내용이 response에 담긴다.
    message = build_message(state)
    response = interrupt(message)
    decision = response["decision"]

    # 2단계: 승인이나 거절이면 그대로 저장한다.
    if decision != "edit":
        return {"decision": decision}

    # 3단계: 수정이면 선택한 ID가 있는지 검사한다. 없으면 선택을 바꾸지 않고 다시 묻는다.
    option = choose_option(response["option_id"])
    if option is None:
        return {"decision": "again"}

    # 4단계: 선택을 바꾸고 다시 승인을 받는다.
    return {"decision": "again", "option_id": option["id"]}


def build_message(state):
    """승인 화면에 보여 줄 제안과 선택지 목록을 만든다."""
    selected = choose_option(state["option_id"])
    lines = [
        f"제안 · {state['proposal']}",
        f"현재 선택 · {selected['id']} ({selected['label']})",
        "선택지",
    ]
    for option in SCENARIO["options"]:
        lines.append(f"- {option['id']}: {option['label']}")
    return "\n".join(lines)


def route_approval(state: MissionState):
    return state["decision"]


def execute_approved(state: MissionState):
    """승인된 선택지를 업무 데이터에 반영한다."""
    # 1단계: 승인된 선택지를 찾는다.
    option = choose_option(state["option_id"])

    # 2단계: 반영한다. 데이터가 바뀌었는지와 이미 반영했는지는 apply_approved가 검사한다.
    result = apply_approved(option, state["operation_id"], state["baseline"])

    # 3단계: 화면에 보여 줄 결과를 저장한다.
    return {"result": result}


def reject_change(state: MissionState):
    return {"result": "거절했습니다. 업무 데이터는 변경하지 않았습니다."}
