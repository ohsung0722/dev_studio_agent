from uuid import uuid4

from langgraph.runtime import Runtime

from domain import current_snapshot
from state_v3 import MissionContext, MissionState


def load_preference(state: MissionState, runtime: Runtime[MissionContext]):
    """사용자의 선호를 불러오고 새 미션에 필요한 값을 준비한다."""
    # 1단계: 이 사용자의 선호를 보관할 위치를 정한다. 사용자마다 위치가 달라 서로 섞이지 않는다.
    store = runtime.store
    namespace = ("v3_preferences", state["user_id"])
    key = "profile"

    # 2단계: 이번에 입력한 선호가 있으면 저장한다.
    preferred = state.get("preferred", "")
    if preferred:
        store.put(namespace, key, {"preference": preferred})

    # 3단계: 저장된 선호를 조회한다. 저장한 적이 없으면 빈 문자열을 쓴다.
    preference = ""
    saved = store.get(namespace, key)
    if saved is not None:
        preference = saved.value["preference"]
 
    # 4단계: 새 미션의 값을 state에 저장한다.
    return {
        "preference": preference,
        "operation_id": str(uuid4()),    # 같은 변경이 두 번 저장되지 않게 구분하는 번호
        "baseline": current_snapshot(),  # 승인할 때 데이터가 바뀌었는지 비교할 원본
        "decision": "",
        "result": "",
    }
