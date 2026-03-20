"""Chapter CRUD endpoints."""

import logging
import uuid
from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, HTTPException

from ..database import get_db
from ..schemas.chapter import ChapterCreate, ChapterUpdate, ChapterReorder, ChapterResponse
from ..services.knowledge_sync import sync_chapter
from ..services.timed_sync import run_timed_sync

router = APIRouter(prefix="/api/v1/projects/{project_id}/chapters", tags=["chapters"])
logger = logging.getLogger(__name__)
SYNC_TIMEOUT_SECONDS = 0.05


def _row_to_response(r) -> ChapterResponse:
    return ChapterResponse(
        id=r["id"], project_id=r["project_id"], title=r["title"],
        order_index=r["order_index"], ov_uri=r["ov_uri"],
        content_json=r["content_json"],
        content_text=r["content_text"], word_count=r["word_count"],
        status=r["status"], created_at=r["created_at"], updated_at=r["updated_at"],
    )


@router.get("", response_model=List[ChapterResponse])
def list_chapters(project_id: str):
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM chapters WHERE project_id = ? ORDER BY order_index",
            (project_id,),
        ).fetchall()
        return [_row_to_response(r) for r in rows]


@router.post("", response_model=ChapterResponse, status_code=201)
def create_chapter(project_id: str, data: ChapterCreate):
    chapter_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    word_count = len(data.content_text)

    with get_db() as conn:
        # Verify project exists
        if not conn.execute("SELECT 1 FROM projects WHERE id = ?", (project_id,)).fetchone():
            raise HTTPException(status_code=404, detail="Project not found")

        # Get next order index
        row = conn.execute(
            "SELECT COALESCE(MAX(order_index), -1) + 1 as next_idx FROM chapters WHERE project_id = ?",
            (project_id,),
        ).fetchone()
        order_index = row["next_idx"]

        conn.execute(
            """INSERT INTO chapters (id, project_id, title, order_index, ov_uri, content_json, content_text, word_count, status, created_at, updated_at)
               VALUES (?, ?, ?, ?, '', ?, ?, ?, 'draft', ?, ?)""",
            (chapter_id, project_id, data.title, order_index, data.content_json, data.content_text, word_count, now, now),
        )

    sync_result = run_timed_sync(
        operation_name=f"chapter sync for {chapter_id}",
        sync_fn=sync_chapter,
        logger=logger,
        timeout_seconds=SYNC_TIMEOUT_SECONDS,
        args=(
            project_id,
            {
                "id": chapter_id,
                "project_id": project_id,
                "title": data.title,
                "order_index": order_index,
                "content_json": data.content_json,
                "content_text": data.content_text,
                "word_count": word_count,
                "status": "draft",
            },
        ),
    )
    ov_uri = sync_result.get("ov_uri", "")
    if ov_uri:
        with get_db() as conn:
            conn.execute("UPDATE chapters SET ov_uri = ? WHERE id = ?", (ov_uri, chapter_id))

    return ChapterResponse(
        id=chapter_id, project_id=project_id, title=data.title,
        order_index=order_index, ov_uri=ov_uri, content_json=data.content_json,
        content_text=data.content_text, word_count=word_count,
        status="draft", created_at=now, updated_at=now,
    )


@router.get("/{chapter_id}", response_model=ChapterResponse)
def get_chapter(project_id: str, chapter_id: str):
    with get_db() as conn:
        r = conn.execute(
            "SELECT * FROM chapters WHERE id = ? AND project_id = ?",
            (chapter_id, project_id),
        ).fetchone()
        if not r:
            raise HTTPException(status_code=404, detail="Chapter not found")
        return _row_to_response(r)


@router.put("/{chapter_id}", response_model=ChapterResponse)
def update_chapter(project_id: str, chapter_id: str, data: ChapterUpdate):
    with get_db() as conn:
        existing = conn.execute(
            "SELECT * FROM chapters WHERE id = ? AND project_id = ?",
            (chapter_id, project_id),
        ).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Chapter not found")

        updates = {}
        if data.title is not None:
            updates["title"] = data.title
        if data.content_json is not None:
            updates["content_json"] = data.content_json
        if data.content_text is not None:
            updates["content_text"] = data.content_text
            updates["word_count"] = len(data.content_text)
        content_changed = data.content_json is not None or data.content_text is not None
        if content_changed and data.status is None:
            updates["status"] = "draft"
        if data.status is not None:
            updates["status"] = data.status

        if updates:
            updates["updated_at"] = datetime.now(timezone.utc).isoformat()
            set_clause = ", ".join(f"{k} = ?" for k in updates)
            values = list(updates.values()) + [chapter_id]
            conn.execute(f"UPDATE chapters SET {set_clause} WHERE id = ?", values)

        current = conn.execute(
            "SELECT * FROM chapters WHERE id = ? AND project_id = ?",
            (chapter_id, project_id),
        ).fetchone()

    sync_result = run_timed_sync(
        operation_name=f"chapter sync for {chapter_id}",
        sync_fn=sync_chapter,
        logger=logger,
        timeout_seconds=SYNC_TIMEOUT_SECONDS,
        args=(project_id, dict(current)),
    )
    ov_uri = sync_result.get("ov_uri", current["ov_uri"])
    if ov_uri and ov_uri != current["ov_uri"]:
        with get_db() as conn:
            conn.execute("UPDATE chapters SET ov_uri = ? WHERE id = ?", (ov_uri, chapter_id))

    return get_chapter(project_id, chapter_id)


@router.delete("/{chapter_id}", status_code=204)
def delete_chapter(project_id: str, chapter_id: str):
    with get_db() as conn:
        r = conn.execute(
            "DELETE FROM chapters WHERE id = ? AND project_id = ?",
            (chapter_id, project_id),
        )
        if r.rowcount == 0:
            raise HTTPException(status_code=404, detail="Chapter not found")


@router.put("", response_model=List[ChapterResponse])
def reorder_chapters(project_id: str, data: ChapterReorder):
    with get_db() as conn:
        for idx, cid in enumerate(data.chapter_ids):
            conn.execute(
                "UPDATE chapters SET order_index = ? WHERE id = ? AND project_id = ?",
                (idx, cid, project_id),
            )
    return list_chapters(project_id)
