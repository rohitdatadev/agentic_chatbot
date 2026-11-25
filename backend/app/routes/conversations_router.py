import uuid
from typing import List
from fastapi import APIRouter, HTTPException
from app.models.schemas import (
    ConversationItem,
    ConversationDetail,
    ConversationCreateRequest,
    ConversationRenameRequest
)
from app.services import conversation_service

router = APIRouter(prefix="/api/conversations", tags=["Conversations"])

@router.get("", response_model=List[ConversationItem])
async def list_conversations():
    """Returns all conversations ordered by recent activity."""
    return await conversation_service.list_conversations()

@router.post("", response_model=ConversationItem)
async def create_conversation(req: ConversationCreateRequest):
    """Creates a new conversation record."""
    conv_id = req.id or f"thread_{uuid.uuid4().hex[:12]}"
    title = req.title or "New Thread"
    await conversation_service.ensure_conversation(conv_id, title)
    conv = await conversation_service.get_conversation(conv_id)
    if not conv:
        raise HTTPException(status_code=500, detail="Failed to initialize conversation")
    return ConversationItem(
        id=conv.id,
        title=conv.title,
        summary=conv.summary,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        message_count=0
    )

@router.get("/{conv_id}", response_model=ConversationDetail)
async def get_conversation(conv_id: str):
    """Retrieves full conversation details and chronological message history."""
    conv = await conversation_service.get_conversation(conv_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conv

@router.patch("/{conv_id}")
async def rename_conversation(conv_id: str, req: ConversationRenameRequest):
    """Updates the title of a conversation."""
    success = await conversation_service.rename_conversation(conv_id, req.title)
    if not success:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {"status": "ok", "id": conv_id, "title": req.title}

@router.delete("/{conv_id}")
async def delete_conversation(conv_id: str):
    """Deletes a conversation, its messages, and LangGraph checkpoints."""
    success = await conversation_service.delete_conversation(conv_id)
    if not success:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {"status": "ok", "deleted_id": conv_id}

@router.get("/{conv_id}/memories")
async def get_conversation_memories(conv_id: str):
    """Retrieves active structured memories and rolling summary for a conversation."""
    from app.services import memory_service
    conv = await conversation_service.get_conversation(conv_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    facts = await memory_service.get_active_facts(conv_id)
    return {
        "conversation_id": conv_id,
        "summary": conv.summary or "",
        "facts": facts
    }

