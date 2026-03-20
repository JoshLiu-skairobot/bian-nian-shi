from pydantic import BaseModel
from typing import Optional, List


class ChatMessageSend(BaseModel):
    chapter_id: Optional[str] = None
    content: str
    context_mode: str = "auto"  # "auto" | "manual"
    selected_context: List[str] = []  # ["characters", "timeline", "world"]


class ChatMessageResponse(BaseModel):
    id: str
    project_id: str
    chapter_id: Optional[str] = None
    role: str
    content: str
    context_sources: str
    created_at: str
