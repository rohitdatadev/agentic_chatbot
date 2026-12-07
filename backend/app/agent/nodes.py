from datetime import datetime
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_core.runnables import RunnableConfig

from app.agent.state import ChatState
from app.integrations.mcp.manager import mcp_manager
from app.memory.context_assembler import assemble_context
from app.services.llm_factory import get_chat_model
from app.tools import get_tools

MAX_TOOL_ROUNDS_PER_TURN = 3

# Default conversational model
model = get_chat_model()


async def chatbot_node(state: ChatState, config: RunnableConfig):
    """
    Constructs multi-tier hybrid context and generates response via the selected LLM provider,
    including any mid-turn tool call / tool result messages in the active ReAct loop.
    """
    configurable = config.get("configurable", {})
    thread_id = configurable.get("thread_id", "default-thread")
    provider = configurable.get("provider")
    model_name = configurable.get("model")

    messages = state.get("messages", [])
    user_prompt = ""
    last_human_idx = -1
    for idx in range(len(messages) - 1, -1, -1):
        msg = messages[idx]
        if isinstance(msg, HumanMessage) or (hasattr(msg, "type") and msg.type == "human"):
            user_prompt = msg.content if isinstance(msg.content, str) else str(msg.content)
            last_human_idx = idx
            break

    context_messages = await assemble_context(conv_id=thread_id, current_user_query=user_prompt)

    mid_turn_msgs = messages[last_human_idx + 1 :] if last_human_idx != -1 else []
    tool_rounds = sum(
        1 for m in mid_turn_msgs
        if isinstance(m, ToolMessage) or getattr(m, "type", None) == "tool"
    )

    tools = get_tools()
    active_model = get_chat_model(provider=provider, model=model_name) if (provider or model_name) else model
    can_call_tools = bool(tools) and tool_rounds < MAX_TOOL_ROUNDS_PER_TURN

    if can_call_tools:
        now_str = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z (%A)")
        if context_messages and isinstance(context_messages[0], SystemMessage):
            extra_sections = [f"\n\n### Current Date & Time:\n- {now_str}"]
            hints = mcp_manager.get_context_hints()
            if hints:
                extra_sections.append("\n\n### Active Extensions:\n" + "\n".join(f"- {h}" for h in hints))
            context_messages[0] = SystemMessage(content=context_messages[0].content + "".join(extra_sections))
        if mid_turn_msgs:
            context_messages.extend(mid_turn_msgs)
        model_with_tools = active_model.bind_tools(tools)
    else:
        tool_outputs = [
            f"[{getattr(m, 'name', 'tool')}]: {m.content}"
            for m in mid_turn_msgs
            if (isinstance(m, ToolMessage) or getattr(m, "type", None) == "tool") and m.content
        ]
        if tool_outputs:
            merged_content = (
                f"User question: {user_prompt}\n\n"
                "Search and tool results:\n\n"
                + "\n\n".join(tool_outputs)
                + "\n\nWrite a clear, helpful final response to the user in plain text/markdown using the results above. "
                "Do NOT attempt to call any tools."
            )
            if context_messages and isinstance(context_messages[0], SystemMessage):
                context_messages[0] = SystemMessage(
                    content=(
                        "You are a helpful conversational assistant. "
                        "Synthesize a clear, accurate final answer from the provided tool results. "
                        "Do not call any tools."
                    )
                )
            if context_messages and isinstance(context_messages[-1], HumanMessage):
                context_messages[-1] = HumanMessage(content=merged_content)
            else:
                context_messages.append(HumanMessage(content=merged_content))
        model_with_tools = active_model

    response = await model_with_tools.ainvoke(context_messages)
    return {"messages": [response]}
