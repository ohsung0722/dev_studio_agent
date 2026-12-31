from langgraph.graph import END, START, StateGraph

from nodes.approval import execute_approved, reject_change, request_approval, route_approval
from nodes.memory import load_preference
from nodes.specialists import report_a, report_b
from nodes.supervisor import summarize
from state_v3 import MissionContext, MissionState


def build_graph(checkpointer, store):
    """선호 조회부터 승인 처리까지 이어지는 미션 그래프를 만든다."""
    # 1단계: 노드가 주고받을 상태와 실행할 때 받을 컨텍스트의 형식을 정한다.
    graph = StateGraph(MissionState, context_schema=MissionContext)

    # 2단계: 노드를 등록한다.
    graph.add_node("load_preference", load_preference)
    graph.add_node("report_a", report_a)
    graph.add_node("report_b", report_b)
    graph.add_node("summarize", summarize)
    graph.add_node("request_approval", request_approval)
    graph.add_node("execute_approved", execute_approved)
    graph.add_node("reject_change", reject_change)

    # 3단계: 선호 조회 → 담당자 A → 담당자 B → Supervisor → 승인 순으로 연결한다.
    graph.add_edge(START, "load_preference")
    graph.add_edge("load_preference", "report_a")
    graph.add_edge("report_a", "report_b")
    graph.add_edge("report_b", "summarize")
    graph.add_edge("summarize", "request_approval")

    # 4단계: 승인 응답에 따라 갈라진다. 수정(again)하면 다시 승인을 받는다.
    next_nodes = {
        "approve": "execute_approved",
        "reject": "reject_change",
        "again": "request_approval",
    }
    graph.add_conditional_edges("request_approval", route_approval, next_nodes)

    # 5단계: 실행하거나 거절하면 미션을 끝낸다.
    graph.add_edge("execute_approved", END)
    graph.add_edge("reject_change", END)

    # 6단계: 승인 대기 상태를 보관할 체크포인터와 선호를 보관할 Store를 연결한다.
    return graph.compile(checkpointer=checkpointer, store=store)
