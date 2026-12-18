from langchain_core.messages import AIMessage, SystemMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode

from tools import DOMAIN_TOOLS

SYSTEM_PROMPT = (
    "한국어로 답변하세요. 데이터 조회·계산·변경 요청은 해당 도구를 사용하세요. "
    "ID나 필수 입력이 빠지면 확인 질문을 하세요. 명시적으로 입력한 ID나 값을 임의로 "
    "바꾸지 마세요. 요청한 변경 도구는 한 번만 호출하세요. "
    "실행 결과를 받으면 답하고, 실패한 도구를 같은 입력으로 반복하지 마세요. "
    "변경 도구가 실패하면 값을 바꾸거나 중간 단계를 대신 실행하지 말고 실패 이유만 보고하세요."
)


def build_agent(model=None):
    tools = [tool(function) for function in DOMAIN_TOOLS]
    # shortcut: 모델 이름 고정, 다른 모델이 필요해지면 .env 설정으로 분리
    model = (model or ChatOpenAI(model="gpt-4o-mini", temperature=0)).bind_tools(tools)

    def call_model(state: MessagesState):
        response = model.invoke([SystemMessage(content=SYSTEM_PROMPT), *state["messages"]])
        return {"messages": [response]}

    def route(state: MessagesState):
        last = state["messages"][-1]
        return "tools" if isinstance(last, AIMessage) and last.tool_calls else END

    graph = StateGraph(MessagesState)
    graph.add_node("model", call_model)
    graph.add_node("tools", ToolNode(tools))
    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", route, ["tools", END])
    graph.add_edge("tools", "model")
    return graph.compile()
