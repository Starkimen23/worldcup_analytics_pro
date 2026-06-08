"""Private beta feedback routes."""

from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from backend.auth.dependencies import require_admin_user, require_beta_user
from backend.feedback.storage import append_feedback, read_feedback

router = APIRouter(prefix="/feedback", tags=["feedback"])


class FeedbackRequest(BaseModel):
    page: str
    type: Literal[
        "bug",
        "suggestion",
        "model_feedback",
        "design_feedback",
        "visual_error",
        "strange_model_result",
        "mobile_issue",
        "hard_to_read_chart",
        "content_suggestion",
        "other",
    ]
    message: str = Field(min_length=3, max_length=4000)
    rating: int | None = Field(default=None, ge=1, le=5)
    device: Literal["Desktop", "Celular", "Tablet"] | None = None
    severity: Literal["Baja", "Media", "Alta"] | None = None


@router.post("")
def submit_feedback(
    request: FeedbackRequest,
    user: dict[str, str] = Depends(require_beta_user),
) -> dict:
    """Persist beta feedback in JSONL."""
    append_feedback(
        {
            "username": user["username"],
            "role": user["role"],
            "page": request.page,
            "type": request.type,
            "message": request.message,
            "rating": request.rating,
            "device": request.device,
            "severity": request.severity,
        }
    )
    return {"status": "ok", "message": "Gracias. Tu comentario fue registrado."}


@router.get("")
def list_feedback(
    limit: int = 100,
    user: dict[str, str] = Depends(require_admin_user),
) -> dict:
    """Return latest feedback for admins."""
    return {"feedback": read_feedback(limit=limit), "count": len(read_feedback(limit=limit)), "user": user}
