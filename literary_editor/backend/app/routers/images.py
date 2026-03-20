"""Image endpoints - ComfyUI integration (reserved for future implementation)."""

from typing import List

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter(prefix="/api/v1/projects/{project_id}/images", tags=["images"])


class ImageGenerateRequest(BaseModel):
    prompt: str
    workflow: str = "default"
    params: dict = {}


class ImageResponse(BaseModel):
    id: str
    project_id: str
    chapter_id: str
    prompt: str
    file_path: str
    created_at: str


@router.post("/generate", response_model=dict)
def generate_image(project_id: str, data: ImageGenerateRequest):
    """Generate image via ComfyUI. Currently not implemented."""
    raise HTTPException(
        status_code=501,
        detail="ComfyUI integration is not yet implemented. Please configure comfyui in ov.conf first.",
    )


@router.get("", response_model=List[ImageResponse])
def list_images(project_id: str):
    """List generated images for a project."""
    from ..database import get_db
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM images WHERE project_id = ? ORDER BY created_at DESC",
            (project_id,),
        ).fetchall()
        return [
            ImageResponse(
                id=r["id"], project_id=r["project_id"],
                chapter_id=r["chapter_id"], prompt=r["prompt"],
                file_path=r["file_path"], created_at=r["created_at"],
            )
            for r in rows
        ]
