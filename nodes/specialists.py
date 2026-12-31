import json

from langchain.agents import create_agent
from langchain_core.messages import HumanMessage
from langgraph.runtime import Runtime

from domain import SCENARIO
from state_v3 import MissionContext, MissionState
from tools import DOMAIN_TOOLS


MAX_STEPS = 20  # 도구 호출이 끝없이 반복되지 않게 막는다.


def build_specialists(model, search_tool):
    # TODO(Q1): 역할마다 읽기 전용 도구를 선택해 전문 Agent를 두 개 구성한다.
    raise NotImplementedError('Q1 구현 필요')


def write_report(agent, request):
    '''Agent에게 요청을 보내고 보고서를 문자열로 받는다'''
    # 5단계: 요청 보내고 Agent가 필요한 도구 스스로 호출
    messages = [HumanMessage(content=request)]
    result = agent.invoke(
        {'messages': messages}, 
        config={'recursion_limit': MAX_STEPS}
    )

    # 6단계: 마지막 메시지가 최종 보고서
    report = result['messages'][-1]
    return report.text



def report_a(state: MissionState, runtime: Runtime[MissionContext]):
    request = json.dumps({"요청": state["request"], "상황": SCENARIO["event"],
                          "선호": state.get("preference", "")}, ensure_ascii=False)
    return {"expert_a": runtime.context["experts"][0](request)}


def report_b(state: MissionState, runtime: Runtime[MissionContext]):
    request = json.dumps({"요청": state["request"], "상황": SCENARIO["event"],
                          "선호": state.get("preference", "")}, ensure_ascii=False)
    return {"expert_b": runtime.context["experts"][1](request)}
