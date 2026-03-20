"""Chat endpoints - REST for history, WebSocket for streaming."""

from typing import List, Optional

from fastapi import APIRouter

from ..database import get_db
from ..schemas.chat import ChatMessageResponse

router = APIRouter(prefix="/api/v1/projects/{project_id}/chat", tags=["chat"])


@router.get("", response_model=List[ChatMessageResponse])
def list_messages(project_id: str, chapter_id: Optional[str] = None, limit: int = 50, offset: int = 0):
    with get_db() as conn:
        if chapter_id:
            rows = conn.execute(
                "SELECT * FROM chat_messages WHERE project_id = ? AND chapter_id = ? ORDER BY created_at DESC LIMIT ? OFFSET ?",
                (project_id, chapter_id, limit, offset),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM chat_messages WHERE project_id = ? ORDER BY created_at DESC LIMIT ? OFFSET ?",
                (project_id, limit, offset),
            ).fetchall()
        return [
            ChatMessageResponse(
                id=r["id"], project_id=r["project_id"], role=r["role"],
                chapter_id=r["chapter_id"] if "chapter_id" in r.keys() else None,
                content=r["content"], context_sources=r["context_sources"],
                created_at=r["created_at"],
            )
            for r in reversed(rows)  # Return in chronological order
        ]


@router.delete("", status_code=204)
def clear_messages(project_id: str, chapter_id: Optional[str] = None):
    """Clear all chat messages for a project."""
    with get_db() as conn:
        if chapter_id:
            conn.execute(
                "DELETE FROM chat_messages WHERE project_id = ? AND chapter_id = ?",
                (project_id, chapter_id),
            )
        else:
            conn.execute("DELETE FROM chat_messages WHERE project_id = ?", (project_id,))
