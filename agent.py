from functools import partial

from langchain_core.messages import SystemMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from tools import DOMAIN_TOOLS

SYSTEM_PROMPT = (
    "한국어로 답변하세요. 데이터 조회·계산·변경 요청은 해당 도구를 사용하세요. "
    "ID나 필수 입력이 빠지면 확인 질문을 하세요. 명시적으로 입력한 ID나 값을 임의로 "
    "바꾸지 마세요. 요청한 변경 도구는 한 번만 호출하세요. "
    "실행 결과를 받으면 답하고, 실패한 도구를 같은 입력으로 반복하지 마세요. "
    "변경 도구가 실패하면 값을 바꾸거나 중간 단계를 대신 실행하지 말고 실패 이유만 보고하세요."
)


def call_model(state: MessagesState, model):
    response = model.invoke([SystemMessage(content=SYSTEM_PROMPT), *state["messages"]])
    return {"messages": [response]}


def build_agent(model=None):
    tools = [tool(function) for function in DOMAIN_TOOLS]

    model = (model or ChatOpenAI(model="gpt-6-luna", temperature=0)).bind_tools(tools)

    graph = StateGraph(MessagesState)
    graph.add_node("model", partial(call_model, model=model))
    graph.add_node("tools", ToolNode(tools))
    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", tools_condition)
    graph.add_edge("tools", "model")
    return graph.compile()
