"""Database-backed search suggestions endpoint."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.dependencies import get_db
from app.schemas.search import SearchSuggestionsResponse, SuggestionEntityType
from app.services import suggestions_service


router = APIRouter()


@router.get(
    "/suggestions",
    response_model=SearchSuggestionsResponse,
    summary="Get database-backed search suggestions",
    description=(
        "Return ranked autocomplete suggestions across facilities, healthcare "
        "professionals, medical services, CGHS procedures, and PMBI medicines. "
        "Returns an empty list for queries shorter than 2 characters."
    ),
)
def get_search_suggestions(
    q: str | None = Query(
        default=None,
        max_length=100,
        description="Search term or prefix (minimum 2 non-whitespace characters for results)",
    ),
    entity_type: list[SuggestionEntityType] | None = Query(
        default=None,
        description="Optional repeatable filter restricting entity types",
    ),
    limit: int = Query(
        default=10,
        ge=1,
        le=25,
        description="Maximum suggestions to return (1-25)",
    ),
    db: Session = Depends(get_db),
) -> SearchSuggestionsResponse:
    """Return deduplicated, relevance-ranked suggestions from actual PostgreSQL records."""
    return suggestions_service.get_search_suggestions(
        db,
        q=q,
        entity_types=entity_type,
        limit=limit,
    )
