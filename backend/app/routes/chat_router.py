import json
import time
import asyncio
import logging
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from langchain_core.messages import HumanMessage
from app.config import settings
from app.models.schemas import ChatRequest
from app.database import get_checkpointer
from app.agent.graph import build_graph
from app.memory import (
    embedding_service,
    memory_service,
    summary_service,
)
from app.services import (
    conversation_service,
    pii_service,
    titling_service,
)
from app.services.pii_stream import StreamingDeanonymizer

logger = logging.getLogger("chat_router")
router = APIRouter(prefix="/api/chat", tags=["Chat"])

async def run_post_chat_maintenance(
    conv_id: str,
    user_msg_id: str,
    user_prompt: str,
    ast_msg_id: str,
    assistant_reply: str
):
    """
    Executes all asynchronous memory maintenance operations in the background
    to ensure zero latency penalty on the client SSE stream:
      1. Generates and stores vector embeddings for message retrieval.
      2. Extracts structured facts, constraints, and preferences.
      3. Checks and updates the rolling conversation summary if threshold is reached.
      4. Auto-generates conversation title if thread is newly initiated.
    """
    # 1. Vector Embeddings Generation & Persistence
    if settings.ENABLE_EMBEDDING_MEMORY:
        try:
            u_emb = await embedding_service.generate_embedding(user_prompt)
            if u_emb:
                await embedding_service.save_message_embedding(user_msg_id, u_emb)
            
            if assistant_reply:
                a_emb = await embedding_service.generate_embedding(assistant_reply)
                if a_emb:
                    await embedding_service.save_message_embedding(ast_msg_id, a_emb)
        except Exception as exc:
            logger.error(f"Error persisting embeddings for thread {conv_id}: {exc}")

    # 2. Structured Fact & Preference Extraction
    try:
        if assistant_reply:
            facts = await memory_service.extract_facts_from_turn(user_prompt, assistant_reply)
            if facts:
                await memory_service.upsert_facts(conv_id, facts)
    except Exception as exc:
        logger.error(f"Error extracting facts for thread {conv_id}: {exc}")

    # 3. Rolling Conversation Summarization
    try:
        await summary_service.maybe_update_summary(conv_id)
    except Exception as exc:
        logger.error(f"Error updating summary for thread {conv_id}: {exc}")

    # 4. Asynchronous Auto-Titling
    try:
        if assistant_reply:
            await titling_service.generate_and_save_title(
                conv_id=conv_id,
                user_prompt=user_prompt,
                assistant_reply=assistant_reply
            )
    except Exception as exc:
        logger.error(f"Error titling conversation {conv_id}: {exc}")

async def stream_graph_execution(
    thread_id: str,
    graph_input,
    vault_map: dict[str, str],
    user_msg_id: str | None = None,
    anonymized_prompt: str = "",
    provider: str | None = None,
    model: str | None = None,
):
    """
    Shared SSE generator for both /api/chat and /api/approvals.
    Handles streaming tokens, tool_status events, LangGraph interrupt() detection,
    and post-turn persistence once the turn finishes without interruption.
    """
    start_time = time.perf_counter()
    checkpointer = get_checkpointer()
    graph = build_graph(checkpointer)

    configurable = {"thread_id": thread_id, "vault_map": vault_map}
    if provider:
        configurable["provider"] = provider
    if model:
        configurable["model"] = model
    config = {"configurable": configurable}

    accumulated_content = ""
    deanonymizer = StreamingDeanonymizer(vault_map)

    try:
        async for event in graph.astream_events(graph_input, config=config, version="v2"):
            if event["event"] == "on_tool_start":
                tool_name = event.get("name", "tool")
                yield f"data: {json.dumps({'tool_status': {'tool': tool_name, 'status': 'running'}})}\n\n"
            elif event["event"] == "on_tool_end":
                tool_name = event.get("name", "tool")
                yield f"data: {json.dumps({'tool_status': {'tool': tool_name, 'status': 'completed'}})}\n\n"
            elif event["event"] == "on_chat_model_stream":
                chunk = event["data"]["chunk"]
                if chunk.content:
                    delta_text = ""
                    if isinstance(chunk.content, str):
                        delta_text = chunk.content
                    elif isinstance(chunk.content, list):
                        delta_text = "".join(
                            [p.get("text", "") if isinstance(p, dict) else str(p) for p in chunk.content]
                        )

                    if delta_text:
                        accumulated_content += delta_text
                        deanonymized_delta = deanonymizer.process_chunk(delta_text)
                        if deanonymized_delta:
                            yield f"data: {json.dumps({'delta': deanonymized_delta})}\n\n"

        # Check if LangGraph paused on an approval interrupt()
        state = await graph.aget_state(config)
        pending_interrupt = None
        for task in getattr(state, "tasks", ()) or ():
            interrupts = getattr(task, "interrupts", ()) or ()
            if interrupts:
                pending_interrupt = getattr(interrupts[0], "value", interrupts[0])
                break

        if pending_interrupt is not None:
            final_delta = deanonymizer.flush()
            if final_delta:
                yield f"data: {json.dumps({'delta': final_delta})}\n\n"
            yield f"data: {json.dumps({'approval_required': pending_interrupt})}\n\n"
            yield "data: [DONE]\n\n"
            return

        final_delta = deanonymizer.flush()
        if final_delta:
            yield f"data: {json.dumps({'delta': final_delta})}\n\n"

        elapsed = f"{(time.perf_counter() - start_time):.1f}s"

        ast_msg_id = await conversation_service.save_message(
            conv_id=thread_id,
            role="assistant",
            content=accumulated_content,
            latency=elapsed
        )

        if user_msg_id:
            asyncio.create_task(
                run_post_chat_maintenance(
                    conv_id=thread_id,
                    user_msg_id=user_msg_id,
                    user_prompt=anonymized_prompt,
                    ast_msg_id=ast_msg_id,
                    assistant_reply=accumulated_content
                )
            )

    except Exception as exc:
        logger.error(f"Streaming error on thread {thread_id}: {exc}")
        yield f"data: {json.dumps({'error': str(exc)})}\n\n"

    yield "data: [DONE]\n\n"


async def stream_chat_response(
    thread_id: str,
    user_prompt: str,
    provider: str | None = None,
    model: str | None = None,
):
    # 0. Anonymize user prompt and retrieve/update thread PII vault
    anonymized_prompt, vault_map = await pii_service.anonymize_text(thread_id, user_prompt)

    # 1. Save anonymized prompt to PostgreSQL messages table (Privacy at rest)
    user_msg_id = await conversation_service.save_message(
        conv_id=thread_id,
        role="user",
        content=anonymized_prompt
    )

    inputs = {"messages": [HumanMessage(content=anonymized_prompt)]}
    async for chunk in stream_graph_execution(
        thread_id=thread_id,
        graph_input=inputs,
        vault_map=vault_map,
        user_msg_id=user_msg_id,
        anonymized_prompt=anonymized_prompt,
        provider=provider,
        model=model,
    ):
        yield chunk

@router.post("")
async def chat_endpoint(req: ChatRequest):
    prompt_text = req.get_prompt_text()
    if not prompt_text:
        async def empty_stream():
            yield f"data: {json.dumps({'error': 'Message content cannot be empty'})}\n\n"
            yield "data: [DONE]\n\n"
        return StreamingResponse(empty_stream(), media_type="text/event-stream")

    return StreamingResponse(
        stream_chat_response(req.thread_id, prompt_text, provider=req.provider, model=req.model),
        media_type="text/event-stream"
    )
