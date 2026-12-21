"""Medical diagnostic service catalog endpoints."""

from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.exceptions import ErrorResponse
from app.db.dependencies import get_db
from app.schemas.common import PaginatedResponse
from app.schemas.service import MedicalServiceDetail, MedicalServiceListItem
from app.services import services_service


router = APIRouter()


@router.get(
    "",
    response_model=PaginatedResponse[MedicalServiceListItem],
    summary="List medical services",
    description="Browse laboratory and radiology services with patient guides and reference prices.",
)
def list_services(
    q: str | None = Query(
        default=None,
        max_length=100,
        description="Search service name or patient guide",
    ),
    service_type: str | None = Query(
        default=None,
        max_length=64,
        description="Service type (Laboratory or Radiology)",
    ),
    category: str | None = Query(default=None, max_length=100, description="Service category"),
    sort_by: Literal["relevance", "service_id", "service_name"] | None = Query(
        default=None,
        description="Allowed sort field (defaults to relevance when q is provided, else service_id)",
    ),
    sort_order: Literal["asc", "desc"] = Query(default="asc", description="Sort direction"),
    page: int = Query(default=1, ge=1, description="Page number (1-indexed)"),
    page_size: int = Query(default=20, ge=1, le=100, description="Items per page (max 100)"),
    db: Session = Depends(get_db),
) -> PaginatedResponse[MedicalServiceListItem]:
    """Return paginated medical diagnostic services from PostgreSQL."""
    return services_service.list_services(
        db,
        q=q,
        service_type=service_type,
        category=category,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/{service_id}",
    response_model=MedicalServiceDetail,
    summary="Get medical service detail",
    description="Retrieve a single medical service with reference price and source metadata.",
    responses={404: {"model": ErrorResponse, "description": "Medical service not found"}},
)
def get_service_detail(
    service_id: str,
    db: Session = Depends(get_db),
) -> MedicalServiceDetail:
    """Return full details for a single medical service by service_id."""
    return services_service.get_service_detail(db, service_id=service_id)
