"""Public email-preference endpoints."""

from fastapi import APIRouter, Query

from backend.services.email_queue_service import mark_unsubscribed

router = APIRouter(prefix="/email", tags=["email"])
UNSUBSCRIBE_MESSAGE = "Te diste de baja correctamente de futuras comunicaciones de Draft Analytica."


@router.get("/unsubscribe")
def unsubscribe(token: str = Query(..., min_length=16, max_length=256)) -> dict[str, str]:
    """Opt a user out of future product communications without changing access."""
    mark_unsubscribed(token)
    return {"message": UNSUBSCRIBE_MESSAGE}
