"""Dynamic dataset metadata summary endpoint."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.dependencies import get_db
from app.schemas.metadata import MetadataSummaryResponse
from app.services import metadata_service


router = APIRouter()


@router.get(
    "/summary",
    response_model=MetadataSummaryResponse,
    summary="Get live dataset metadata summary",
    description="Return dynamic record counts and feature capability flags from PostgreSQL.",
)
def get_metadata_summary(db: Session = Depends(get_db)) -> MetadataSummaryResponse:
    """Return live database counts and geographic/feature coverage indicators."""
    return metadata_service.get_metadata_summary(db)
