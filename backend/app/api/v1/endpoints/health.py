"""Application liveness and database readiness health endpoints."""

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.core.config import Settings, get_settings
from app.db.session import check_database_connectivity


router = APIRouter(tags=["Health"])


class LivenessResponse(BaseModel):
    """Lightweight liveness probe response schema."""

    status: str
    application: str
    version: str


class HealthResponse(BaseModel):
    """Application and database readiness response schema."""

    status: str
    application: str
    version: str
    database: str


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Application and database health check",
    description="Verifies FastAPI liveness and PostgreSQL database connectivity via SELECT 1.",
    responses={
        503: {
            "model": HealthResponse,
            "description": "Database connectivity check failed",
        }
    },
)
async def health_check(
    settings: Settings = Depends(get_settings),
) -> HealthResponse | JSONResponse:
    """Return application status and sanitized database connectivity status."""
    db_ok = check_database_connectivity()
    if db_ok:
        return HealthResponse(
            status="ok",
            application=settings.app_name,
            version=settings.app_version,
            database="connected",
        )

    degraded = HealthResponse(
        status="degraded",
        application=settings.app_name,
        version=settings.app_version,
        database="disconnected",
    )
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content=degraded.model_dump(),
    )


@router.get(
    "/health/live",
    response_model=LivenessResponse,
    summary="Application liveness check",
    description="Lightweight liveness probe without external dependency checks.",
)
async def liveness_check(
    settings: Settings = Depends(get_settings),
) -> LivenessResponse:
    """Return application liveness status without querying the database."""
    return LivenessResponse(
        status="ok",
        application=settings.app_name,
        version=settings.app_version,
    )
