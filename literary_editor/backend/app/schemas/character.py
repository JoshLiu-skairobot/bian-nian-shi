from pydantic import BaseModel
from typing import Optional


class CharacterCreate(BaseModel):
    name: str
    aliases: str = "[]"
    description: str = ""
    personality: str = ""
    background: str = ""
    relationships: str = "[]"
    portrait_url: str = ""


class CharacterUpdate(BaseModel):
    name: Optional[str] = None
    aliases: Optional[str] = None
    description: Optional[str] = None
    personality: Optional[str] = None
    background: Optional[str] = None
    relationships: Optional[str] = None
    portrait_url: Optional[str] = None


class CharacterResponse(BaseModel):
    id: str
    project_id: str
    name: str
    ov_uri: str = ""
    aliases: str
    description: str
    personality: str
    background: str
    relationships: str
    portrait_url: str
    created_at: str
    updated_at: str
