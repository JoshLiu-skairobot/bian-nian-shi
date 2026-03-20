from pydantic import BaseModel
from typing import Optional, List


class ChapterCreate(BaseModel):
    title: str
    content_json: str = "{}"
    content_text: str = ""


class ChapterUpdate(BaseModel):
    title: Optional[str] = None
    content_json: Optional[str] = None
    content_text: Optional[str] = None
    status: Optional[str] = None


class ChapterReorder(BaseModel):
    chapter_ids: List[str]


class ChapterResponse(BaseModel):
    id: str
    project_id: str
    title: str
    order_index: int
    ov_uri: str = ""
    content_json: str
    content_text: str
    word_count: int
    status: str
    created_at: str
    updated_at: str
