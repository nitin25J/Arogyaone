"""Database-grounded AI assistant endpoint (stateless, no backend auth required)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import ErrorResponse
from app.db.dependencies import get_db
from app.schemas.assistant import AssistantChatRequest, AssistantChatResponse
from app.services import assistant_service


router = APIRouter()


@router.post(
    "/chat",
    response_model=AssistantChatResponse,
    summary="Chat with the database-grounded Arogyaone assistant",
    description=(
        "Stateless AI assistant grounded strictly in allow-listed Arogyaone database "
        "services. Returns 503 AI_PROVIDER_NOT_CONFIGURED when AI credentials are absent. "
        "Never diagnoses, prescribes, or activates Phase 7 clinical routing."
    ),
    responses={
        422: {"model": ErrorResponse, "description": "Request validation failed"},
        429: {"model": ErrorResponse, "description": "AI provider rate limit exceeded"},
        502: {"model": ErrorResponse, "description": "AI provider upstream error"},
        503: {
            "model": ErrorResponse,
            "description": "AI provider not configured or assistant disabled",
        },
        504: {"model": ErrorResponse, "description": "AI provider timeout"},
    },
)
def assistant_chat(
    payload: AssistantChatRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AssistantChatResponse:
    """Handle one stateless grounded AI assistant request without persisting conversations."""
    return assistant_service.run_assistant_chat(
        db,
        payload=payload,
        settings=settings,
    )
