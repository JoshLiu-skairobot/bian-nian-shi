from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class ProjectCreate(BaseModel):
    title: str
    genre: str = ""
    synopsis: str = ""


class ProjectUpdate(BaseModel):
    title: Optional[str] = None
    genre: Optional[str] = None
    synopsis: Optional[str] = None


class ProjectResponse(BaseModel):
    id: str
    title: str
    genre: str
    synopsis: str
    viking_uri: str
    created_at: str
    updated_at: str
    chapter_count: int = 0
