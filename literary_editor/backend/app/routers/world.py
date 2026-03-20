"""World-building endpoints.

World-building data is stored as a JSON document in the projects table
(using a dedicated column would be cleaner, but for MVP we use a simple
key-value approach with a separate lightweight table).
"""

import logging
from typing import Dict

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..database import get_db
from ..services.knowledge_sync import sync_world
from ..services.timed_sync import run_timed_sync

router = APIRouter(prefix="/api/v1/projects/{project_id}/world", tags=["world"])
logger = logging.getLogger(__name__)
SYNC_TIMEOUT_SECONDS = 0.05


class WorldData(BaseModel):
    """World-building document as structured sections."""
    geography: str = ""
    magic_system: str = ""
    politics: str = ""
    technology: str = ""
    customs: str = ""
    history: str = ""
    other: str = ""


# For MVP, store world data as project metadata in a simple JSON blob
# We'll use a dedicated table later if needed

import json


@router.get("", response_model=WorldData)
def get_world(project_id: str):
    with get_db() as conn:
        row = conn.execute("SELECT synopsis FROM projects WHERE id = ?", (project_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Project not found")

        # World data is stored in a separate row or we create a world_data column
        # For MVP, use a simple approach: store in a JSON file or add column
        world_row = conn.execute(
            "SELECT content_text FROM chapters WHERE project_id = ? AND title = '__world_building__'",
            (project_id,),
        ).fetchone()

        if world_row and world_row["content_text"]:
            try:
                data = json.loads(world_row["content_text"])
                return WorldData(**data)
            except (json.JSONDecodeError, TypeError):
                pass

        return WorldData()


@router.put("", response_model=WorldData)
def update_world(project_id: str, data: WorldData):
    with get_db() as conn:
        if not conn.execute("SELECT 1 FROM projects WHERE id = ?", (project_id,)).fetchone():
            raise HTTPException(status_code=404, detail="Project not found")

        world_json = json.dumps(data.model_dump(), ensure_ascii=False)

        # Upsert: use a special chapter entry for world data
        existing = conn.execute(
            "SELECT id FROM chapters WHERE project_id = ? AND title = '__world_building__'",
            (project_id,),
        ).fetchone()

        if existing:
            conn.execute(
                "UPDATE chapters SET content_text = ?, content_json = ? WHERE id = ?",
                (world_json, world_json, existing["id"]),
            )
        else:
            import uuid
            from datetime import datetime, timezone
            now = datetime.now(timezone.utc).isoformat()
            conn.execute(
                """INSERT INTO chapters (id, project_id, title, order_index, content_json, content_text, word_count, status, created_at, updated_at)
                   VALUES (?, ?, '__world_building__', -1, ?, ?, 0, 'system', ?, ?)""",
                (str(uuid.uuid4()), project_id, world_json, world_json, now, now),
            )

    run_timed_sync(
        operation_name=f"world sync for {project_id}",
        sync_fn=sync_world,
        logger=logger,
        timeout_seconds=SYNC_TIMEOUT_SECONDS,
        args=(project_id, data.model_dump()),
    )

    return data
