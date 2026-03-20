from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ReviewIssue(BaseModel):
    id: str
    type: str  # fact_contradiction | logic_error | ghost_reference | world_violation | timeline_conflict | style_suggestion
    severity: str  # error | warning | info
    claim_text: str
    text_position: List[int] = Field(default_factory=list)
    conflicting_fact: str = ""
    source: str = ""
    explanation: str = ""
    suggestion: str = ""


class ExtractedClaim(BaseModel):
    id: str
    type: str  # character | relationship | world | timeline | style
    claim_text: str
    text_position: List[int] = Field(default_factory=list)
    meta: Dict[str, Any] = Field(default_factory=dict)


class EditorReview(BaseModel):
    id: str
    chapter_id: str
    issues: List[ReviewIssue] = Field(default_factory=list)
    summary: str = ""
    extracted_claims: List[ExtractedClaim] = Field(default_factory=list)
    created_at: str
    writeback_confirmed_at: Optional[str] = None


class ReviewCreateResponse(BaseModel):
    review: EditorReview


class ConfirmWritebackResponse(BaseModel):
    review_id: str
    accepted: bool
    message: str = ""
    writeback_confirmed_at: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
