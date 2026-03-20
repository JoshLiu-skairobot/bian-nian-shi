"""Character CRUD endpoints."""

import logging
import uuid
from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, HTTPException

from ..database import get_db
from ..schemas.character import CharacterCreate, CharacterUpdate, CharacterResponse
from ..services.knowledge_sync import sync_character
from ..services.timed_sync import run_timed_sync

router = APIRouter(prefix="/api/v1/projects/{project_id}/characters", tags=["characters"])
logger = logging.getLogger(__name__)
SYNC_TIMEOUT_SECONDS = 0.05


def _row_to_response(r) -> CharacterResponse:
    return CharacterResponse(
        id=r["id"], project_id=r["project_id"], name=r["name"],
        ov_uri=r["ov_uri"],
        aliases=r["aliases"], description=r["description"],
        personality=r["personality"], background=r["background"],
        relationships=r["relationships"], portrait_url=r["portrait_url"],
        created_at=r["created_at"], updated_at=r["updated_at"],
    )


@router.get("", response_model=List[CharacterResponse])
def list_characters(project_id: str):
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM characters WHERE project_id = ? ORDER BY name",
            (project_id,),
        ).fetchall()
        return [_row_to_response(r) for r in rows]


@router.post("", response_model=CharacterResponse, status_code=201)
def create_character(project_id: str, data: CharacterCreate):
    char_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()

    with get_db() as conn:
        if not conn.execute("SELECT 1 FROM projects WHERE id = ?", (project_id,)).fetchone():
            raise HTTPException(status_code=404, detail="Project not found")

        conn.execute(
            """INSERT INTO characters (id, project_id, name, ov_uri, aliases, description, personality, background, relationships, portrait_url, created_at, updated_at)
               VALUES (?, ?, ?, '', ?, ?, ?, ?, ?, ?, ?, ?)""",
            (char_id, project_id, data.name, data.aliases, data.description,
             data.personality, data.background, data.relationships, data.portrait_url, now, now),
        )

    sync_result = run_timed_sync(
        operation_name=f"character sync for {char_id}",
        sync_fn=sync_character,
        logger=logger,
        timeout_seconds=SYNC_TIMEOUT_SECONDS,
        args=(
            project_id,
            {
                "id": char_id,
                "project_id": project_id,
                "name": data.name,
                "aliases": data.aliases,
                "description": data.description,
                "personality": data.personality,
                "background": data.background,
                "relationships": data.relationships,
                "portrait_url": data.portrait_url,
            },
        ),
    )
    ov_uri = sync_result.get("ov_uri", "")
    if ov_uri:
        with get_db() as conn:
            conn.execute("UPDATE characters SET ov_uri = ? WHERE id = ?", (ov_uri, char_id))

    return CharacterResponse(
        id=char_id, project_id=project_id, name=data.name,
        ov_uri=ov_uri,
        aliases=data.aliases, description=data.description,
        personality=data.personality, background=data.background,
        relationships=data.relationships, portrait_url=data.portrait_url,
        created_at=now, updated_at=now,
    )


@router.get("/{char_id}", response_model=CharacterResponse)
def get_character(project_id: str, char_id: str):
    with get_db() as conn:
        r = conn.execute(
            "SELECT * FROM characters WHERE id = ? AND project_id = ?",
            (char_id, project_id),
        ).fetchone()
        if not r:
            raise HTTPException(status_code=404, detail="Character not found")
        return _row_to_response(r)


@router.put("/{char_id}", response_model=CharacterResponse)
def update_character(project_id: str, char_id: str, data: CharacterUpdate):
    with get_db() as conn:
        existing = conn.execute(
            "SELECT * FROM characters WHERE id = ? AND project_id = ?",
            (char_id, project_id),
        ).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Character not found")

        updates = {}
        for field in ["name", "aliases", "description", "personality", "background", "relationships", "portrait_url"]:
            val = getattr(data, field)
            if val is not None:
                updates[field] = val

        if updates:
            updates["updated_at"] = datetime.now(timezone.utc).isoformat()
            set_clause = ", ".join(f"{k} = ?" for k in updates)
            values = list(updates.values()) + [char_id]
            conn.execute(f"UPDATE characters SET {set_clause} WHERE id = ?", values)

        current = conn.execute(
            "SELECT * FROM characters WHERE id = ? AND project_id = ?",
            (char_id, project_id),
        ).fetchone()

    sync_result = run_timed_sync(
        operation_name=f"character sync for {char_id}",
        sync_fn=sync_character,
        logger=logger,
        timeout_seconds=SYNC_TIMEOUT_SECONDS,
        args=(project_id, dict(current)),
    )
    ov_uri = sync_result.get("ov_uri", current["ov_uri"])
    if ov_uri and ov_uri != current["ov_uri"]:
        with get_db() as conn:
            conn.execute("UPDATE characters SET ov_uri = ? WHERE id = ?", (ov_uri, char_id))

    return get_character(project_id, char_id)


@router.delete("/{char_id}", status_code=204)
def delete_character(project_id: str, char_id: str):
    with get_db() as conn:
        r = conn.execute(
            "DELETE FROM characters WHERE id = ? AND project_id = ?",
            (char_id, project_id),
        )
        if r.rowcount == 0:
            raise HTTPException(status_code=404, detail="Character not found")
