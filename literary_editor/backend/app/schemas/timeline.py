from pydantic import BaseModel
from typing import Optional


class TimelineEventCreate(BaseModel):
    label: str
    description: str = ""
    character_ids: str = "[]"
    chapter_id: str = ""


class TimelineEventUpdate(BaseModel):
    label: Optional[str] = None
    description: Optional[str] = None
    character_ids: Optional[str] = None
    chapter_id: Optional[str] = None


class TimelineEventResponse(BaseModel):
    id: str
    project_id: str
    label: str
    ov_uri: str = ""
    description: str
    character_ids: str
    chapter_id: str
    order_index: int
    created_at: str
