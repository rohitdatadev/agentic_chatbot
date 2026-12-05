from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import START, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from app.agent.nodes import chatbot_node
from app.agent.state import ChatState
from app.tools import get_tools


def build_graph(checkpointer: BaseCheckpointSaver):
    """
    Compiles the LangGraph state machine with persistent async PostgreSQL checkpointer
    and a tool-calling ReAct loop.
    """
    tools = get_tools()
    builder = StateGraph(ChatState)
    builder.add_node("chatbot", chatbot_node)
    builder.add_node("tools", ToolNode(tools))
    builder.add_edge(START, "chatbot")
    builder.add_conditional_edges("chatbot", tools_condition)
    builder.add_edge("tools", "chatbot")

    return builder.compile(checkpointer=checkpointer)
