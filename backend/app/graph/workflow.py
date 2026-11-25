from typing import Annotated, TypedDict
from langchain_core.runnables import RunnableConfig
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.checkpoint.base import BaseCheckpointSaver
from app.config import settings
from app.services.context_assembler import assemble_context

class ChatState(TypedDict):
    messages: Annotated[list, add_messages]

# Primary conversational model
model = ChatGoogleGenerativeAI(
    model=settings.GEMINI_MODEL,
    temperature=settings.TEMPERATURE,
    api_key=settings.GOOGLE_API_KEY,
)

async def chatbot_node(state: ChatState, config: RunnableConfig):
    """
    Constructs multi-tier hybrid context and generates response via Gemini.
    """
    thread_id = config.get("configurable", {}).get("thread_id", "default-thread")
    
    # Get latest user message content
    user_prompt = ""
    for msg in reversed(state.get("messages", [])):
        if isinstance(msg, HumanMessage) or (hasattr(msg, "type") and msg.type == "human"):
            user_prompt = msg.content if isinstance(msg.content, str) else str(msg.content)
            break

    # Assemble hybrid memory context (System prompt, facts, summary, retrieved turns, sliding window)
    context_messages = await assemble_context(conv_id=thread_id, current_user_query=user_prompt)

    response = await model.ainvoke(context_messages)
    return {"messages": [response]}

def build_graph(checkpointer: BaseCheckpointSaver):
    """
    Compiles the LangGraph state machine with persistent async PostgreSQL checkpointer.
    """
    builder = StateGraph(ChatState)
    builder.add_node("chatbot", chatbot_node)
    builder.add_edge(START, "chatbot")
    builder.add_edge("chatbot", END)

    return builder.compile(checkpointer=checkpointer)
