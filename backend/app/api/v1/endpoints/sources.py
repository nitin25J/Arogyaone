"""Provenance source registry endpoints."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.exceptions import ErrorResponse
from app.db.dependencies import get_db
from app.schemas.metadata import SourceItem, SourceListResponse
from app.services import sources_service


router = APIRouter()


@router.get(
    "",
    response_model=SourceListResponse,
    summary="List data provenance sources",
    description="Return verified dataset sources (optionally filtered by q) with dynamic record counts.",
)
def list_sources(
    q: str | None = Query(default=None, max_length=100, description="Search source name, ID, or type"),
    db: Session = Depends(get_db),
) -> SourceListResponse:
    """Return source provenance records from PostgreSQL."""
    return sources_service.list_sources(db, q=q)


@router.get(
    "/{source_id}",
    response_model=SourceItem,
    summary="Get source provenance detail",
    description="Retrieve a single provenance source and its record counts.",
    responses={404: {"model": ErrorResponse, "description": "Source not found"}},
)
def get_source_detail(
    source_id: str,
    db: Session = Depends(get_db),
) -> SourceItem:
    """Return a single source provenance entry by source_id."""
    return sources_service.get_source_detail(db, source_id=source_id)
