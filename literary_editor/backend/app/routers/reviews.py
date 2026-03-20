"""Review endpoints for chapter consistency checks."""

from typing import List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..database import get_db
from ..schemas.review import ConfirmWritebackResponse, EditorReview, ReviewCreateResponse
from ..services.editor_agent import EditorAgent

router = APIRouter(
    prefix="/api/v1/projects/{project_id}/chapters/{chapter_id}/reviews",
    tags=["reviews"],
)

_agent = EditorAgent()


class ReviewRunRequest(BaseModel):
    chapter_text: Optional[str] = None


def _load_chapter(project_id: str, chapter_id: str) -> dict:
    with get_db() as conn:
        chapter = conn.execute(
            "SELECT id, project_id, content_text FROM chapters WHERE id = ? AND project_id = ?",
            (chapter_id, project_id),
        ).fetchone()
    if not chapter:
        raise HTTPException(status_code=404, detail="Chapter not found")
    return dict(chapter)


@router.post("", response_model=ReviewCreateResponse)
async def create_review(project_id: str, chapter_id: str, data: ReviewRunRequest):
    chapter = _load_chapter(project_id, chapter_id)
    chapter_text = data.chapter_text if data.chapter_text is not None else chapter.get("content_text", "")
    if not chapter_text or not chapter_text.strip():
        raise HTTPException(status_code=400, detail="Chapter text is empty")

    result = await _agent.review_chapter(chapter_text=chapter_text, project_id=project_id, chapter_id=chapter_id)
    review = _agent.persist_review(
        chapter_id=chapter_id,
        issues=result["issues"],
        summary=result["summary"],
        extracted_claims=result["extracted_claims"],
    )

    with get_db() as conn:
        conn.execute(
            "UPDATE chapters SET status = 'reviewed' WHERE id = ? AND project_id = ?",
            (chapter_id, project_id),
        )

    return ReviewCreateResponse(review=EditorReview(**review))


@router.get("", response_model=List[EditorReview])
def list_reviews(project_id: str, chapter_id: str):
    _ = _load_chapter(project_id, chapter_id)
    reviews = _agent.list_reviews(chapter_id=chapter_id)
    return [EditorReview(**review) for review in reviews]


@router.get("/latest", response_model=EditorReview)
def latest_review(project_id: str, chapter_id: str):
    _ = _load_chapter(project_id, chapter_id)
    review = _agent.latest_review(chapter_id=chapter_id)
    if not review:
        raise HTTPException(status_code=404, detail="No review found for this chapter")
    return EditorReview(**review)


@router.post("/{review_id}/confirm-writeback", response_model=ConfirmWritebackResponse)
def confirm_writeback(project_id: str, chapter_id: str, review_id: str):
    _ = _load_chapter(project_id, chapter_id)
    result = _agent.confirm_writeback(project_id=project_id, chapter_id=chapter_id, review_id=review_id)
    return ConfirmWritebackResponse(**result)
