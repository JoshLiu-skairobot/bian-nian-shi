"""Project CRUD endpoints."""

import uuid
from datetime import datetime
from typing import List

from fastapi import APIRouter, HTTPException

from ..database import get_db
from ..schemas.project import ProjectCreate, ProjectUpdate, ProjectResponse
from ..services.knowledge_sync import ensure_project_namespace

router = APIRouter(prefix="/api/v1/projects", tags=["projects"])


@router.get("", response_model=List[ProjectResponse])
def list_projects():
    with get_db() as conn:
        rows = conn.execute("""
            SELECT p.*, COUNT(c.id) as chapter_count
            FROM projects p
            LEFT JOIN chapters c ON c.project_id = p.id
            GROUP BY p.id
            ORDER BY p.updated_at DESC
        """).fetchall()
        return [
            ProjectResponse(
                id=r["id"], title=r["title"], genre=r["genre"],
                synopsis=r["synopsis"], viking_uri=r["viking_uri"],
                created_at=r["created_at"], updated_at=r["updated_at"],
                chapter_count=r["chapter_count"],
            )
            for r in rows
        ]


@router.post("", response_model=ProjectResponse, status_code=201)
def create_project(data: ProjectCreate):
    project_id = str(uuid.uuid4())
    viking_uri = f"viking://resources/novels/{project_id}"
    now = datetime.utcnow().isoformat()

    with get_db() as conn:
        conn.execute(
            "INSERT INTO projects (id, title, genre, synopsis, viking_uri, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (project_id, data.title, data.genre, data.synopsis, viking_uri, now, now),
        )

    ensure_project_namespace(project_id)

    return ProjectResponse(
        id=project_id, title=data.title, genre=data.genre,
        synopsis=data.synopsis, viking_uri=viking_uri,
        created_at=now, updated_at=now, chapter_count=0,
    )


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(project_id: str):
    with get_db() as conn:
        r = conn.execute("""
            SELECT p.*, COUNT(c.id) as chapter_count
            FROM projects p
            LEFT JOIN chapters c ON c.project_id = p.id
            WHERE p.id = ?
            GROUP BY p.id
        """, (project_id,)).fetchone()
        if not r:
            raise HTTPException(status_code=404, detail="Project not found")
        return ProjectResponse(
            id=r["id"], title=r["title"], genre=r["genre"],
            synopsis=r["synopsis"], viking_uri=r["viking_uri"],
            created_at=r["created_at"], updated_at=r["updated_at"],
            chapter_count=r["chapter_count"],
        )


@router.put("/{project_id}", response_model=ProjectResponse)
def update_project(project_id: str, data: ProjectUpdate):
    with get_db() as conn:
        existing = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Project not found")

        updates = {}
        if data.title is not None:
            updates["title"] = data.title
        if data.genre is not None:
            updates["genre"] = data.genre
        if data.synopsis is not None:
            updates["synopsis"] = data.synopsis

        if updates:
            updates["updated_at"] = datetime.utcnow().isoformat()
            set_clause = ", ".join(f"{k} = ?" for k in updates)
            values = list(updates.values()) + [project_id]
            conn.execute(f"UPDATE projects SET {set_clause} WHERE id = ?", values)

    return get_project(project_id)


@router.delete("/{project_id}", status_code=204)
def delete_project(project_id: str):
    with get_db() as conn:
        r = conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
        if r.rowcount == 0:
            raise HTTPException(status_code=404, detail="Project not found")
