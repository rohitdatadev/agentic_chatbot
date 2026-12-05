from typing import Optional
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from langgraph.types import Command
from pydantic import BaseModel, Field

from app.routes.chat_router import stream_graph_execution
from app.services import pii_service

router = APIRouter(prefix="/api/approvals", tags=["Approvals"])


class ApprovalRequest(BaseModel):
    thread_id: str = Field(..., description="Conversation thread ID paused on interrupt()")
    approved: bool = Field(..., description="True to approve the pending action, False to reject")
    provider: Optional[str] = None
    model: Optional[str] = None


@router.post("")
async def resolve_approval(req: ApprovalRequest):
    """
    Resumes a paused LangGraph execution after a human-in-the-loop approval decision.
    """
    _, vault_map = await pii_service.anonymize_text(req.thread_id, "")
    resume_cmd = Command(resume={"approved": req.approved})

    return StreamingResponse(
        stream_graph_execution(
            thread_id=req.thread_id,
            graph_input=resume_cmd,
            vault_map=vault_map,
            provider=req.provider,
            model=req.model,
        ),
        media_type="text/event-stream",
    )
