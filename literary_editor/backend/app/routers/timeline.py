"""Timeline event CRUD endpoints."""

import logging
import uuid
from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, HTTPException

from ..database import get_db
from ..schemas.timeline import TimelineEventCreate, TimelineEventUpdate, TimelineEventResponse
from ..services.knowledge_sync import sync_timeline_event
from ..services.timed_sync import run_timed_sync

router = APIRouter(prefix="/api/v1/projects/{project_id}/timeline", tags=["timeline"])
logger = logging.getLogger(__name__)
SYNC_TIMEOUT_SECONDS = 0.05


def _row_to_response(r) -> TimelineEventResponse:
    return TimelineEventResponse(
        id=r["id"], project_id=r["project_id"], label=r["label"],
        ov_uri=r["ov_uri"],
        description=r["description"], character_ids=r["character_ids"],
        chapter_id=r["chapter_id"], order_index=r["order_index"],
        created_at=r["created_at"],
    )


@router.get("", response_model=List[TimelineEventResponse])
def list_events(project_id: str):
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM timeline_events WHERE project_id = ? ORDER BY order_index",
            (project_id,),
        ).fetchall()
        return [_row_to_response(r) for r in rows]


@router.post("", response_model=TimelineEventResponse, status_code=201)
def create_event(project_id: str, data: TimelineEventCreate):
    event_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()

    with get_db() as conn:
        if not conn.execute("SELECT 1 FROM projects WHERE id = ?", (project_id,)).fetchone():
            raise HTTPException(status_code=404, detail="Project not found")

        row = conn.execute(
            "SELECT COALESCE(MAX(order_index), -1) + 1 as next_idx FROM timeline_events WHERE project_id = ?",
            (project_id,),
        ).fetchone()
        order_index = row["next_idx"]

        conn.execute(
            """INSERT INTO timeline_events (id, project_id, label, ov_uri, description, character_ids, chapter_id, order_index, created_at)
               VALUES (?, ?, ?, '', ?, ?, ?, ?, ?)""",
            (event_id, project_id, data.label, data.description, data.character_ids, data.chapter_id, order_index, now),
        )

    sync_result = run_timed_sync(
        operation_name=f"timeline sync for {event_id}",
        sync_fn=sync_timeline_event,
        logger=logger,
        timeout_seconds=SYNC_TIMEOUT_SECONDS,
        args=(
            project_id,
            {
                "id": event_id,
                "project_id": project_id,
                "label": data.label,
                "description": data.description,
                "character_ids": data.character_ids,
                "chapter_id": data.chapter_id,
                "order_index": order_index,
            },
        ),
    )
    ov_uri = sync_result.get("ov_uri", "")
    if ov_uri:
        with get_db() as conn:
            conn.execute("UPDATE timeline_events SET ov_uri = ? WHERE id = ?", (ov_uri, event_id))

    return TimelineEventResponse(
        id=event_id, project_id=project_id, label=data.label,
        ov_uri=ov_uri,
        description=data.description, character_ids=data.character_ids,
        chapter_id=data.chapter_id, order_index=order_index, created_at=now,
    )


@router.put("/{event_id}", response_model=TimelineEventResponse)
def update_event(project_id: str, event_id: str, data: TimelineEventUpdate):
    with get_db() as conn:
        existing = conn.execute(
            "SELECT * FROM timeline_events WHERE id = ? AND project_id = ?",
            (event_id, project_id),
        ).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Event not found")

        updates = {}
        for field in ["label", "description", "character_ids", "chapter_id"]:
            val = getattr(data, field)
            if val is not None:
                updates[field] = val

        if updates:
            set_clause = ", ".join(f"{k} = ?" for k in updates)
            values = list(updates.values()) + [event_id]
            conn.execute(f"UPDATE timeline_events SET {set_clause} WHERE id = ?", values)

        current = conn.execute(
            "SELECT * FROM timeline_events WHERE id = ? AND project_id = ?",
            (event_id, project_id),
        ).fetchone()

    sync_result = run_timed_sync(
        operation_name=f"timeline sync for {event_id}",
        sync_fn=sync_timeline_event,
        logger=logger,
        timeout_seconds=SYNC_TIMEOUT_SECONDS,
        args=(project_id, dict(current)),
    )
    ov_uri = sync_result.get("ov_uri", current["ov_uri"])
    if ov_uri and ov_uri != current["ov_uri"]:
        with get_db() as conn:
            conn.execute("UPDATE timeline_events SET ov_uri = ? WHERE id = ?", (ov_uri, event_id))

    return _row_to_response(
        conn.execute("SELECT * FROM timeline_events WHERE id = ?", (event_id,)).fetchone()
    ) if False else get_event_by_id(project_id, event_id)


def get_event_by_id(project_id: str, event_id: str) -> TimelineEventResponse:
    with get_db() as conn:
        r = conn.execute(
            "SELECT * FROM timeline_events WHERE id = ? AND project_id = ?",
            (event_id, project_id),
        ).fetchone()
        if not r:
            raise HTTPException(status_code=404, detail="Event not found")
        return _row_to_response(r)


@router.delete("/{event_id}", status_code=204)
def delete_event(project_id: str, event_id: str):
    with get_db() as conn:
        r = conn.execute(
            "DELETE FROM timeline_events WHERE id = ? AND project_id = ?",
            (event_id, project_id),
        )
        if r.rowcount == 0:
            raise HTTPException(status_code=404, detail="Event not found")
