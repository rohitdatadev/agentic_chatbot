from datetime import datetime
from typing import List, Optional, Any
from pydantic import BaseModel, Field

class MessageSchema(BaseModel):
    id: str
    conversation_id: str
    role: str
    content: str
    latency: Optional[str] = None
    created_at: Optional[datetime] = None

class ChatRequest(BaseModel):
    thread_id: str = Field(default="default-thread", description="Unique ID of the conversation thread")
    content: Optional[str] = Field(default=None, description="Latest message prompt from the user")
    messages: Optional[List[Any]] = Field(default=None, description="Optional legacy list of chat messages")
    provider: Optional[str] = Field(default=None, description="Optional LLM provider override ('google' or 'portkey')")
    model: Optional[str] = Field(default=None, description="Optional model override (e.g. '@slug/model')")

    def get_prompt_text(self) -> str:
        if self.content and self.content.strip():
            return self.content.strip()
        if self.messages:
            for m in reversed(self.messages):
                if isinstance(m, dict) and m.get("role") == "user":
                    return m.get("content", "").strip()
                elif hasattr(m, "role") and getattr(m, "role") == "user":
                    return getattr(m, "content", "").strip()
        return ""

class ConversationItem(BaseModel):
    id: str
    title: str
    summary: Optional[str] = ""
    created_at: datetime
    updated_at: datetime
    message_count: int = 0

class ConversationDetail(BaseModel):
    id: str
    title: str
    summary: Optional[str] = ""
    created_at: datetime
    updated_at: datetime
    messages: List[MessageSchema] = []

class ConversationCreateRequest(BaseModel):
    id: Optional[str] = None
    title: Optional[str] = "New Thread"

class ConversationRenameRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=120)
