"""Pydantic schemas for database-backed search suggestions."""

from typing import Literal

from pydantic import BaseModel, Field


SuggestionEntityType = Literal[
    "facility",
    "professional",
    "service",
    "procedure",
    "medicine",
]


class SearchSuggestionItem(BaseModel):
    """Single autocomplete/suggestion entry backed by an actual database record."""

    entity_type: SuggestionEntityType
    entity_id: str
    label: str
    subtitle: str | None = None
    source_id: str
    match_type: Literal["exact", "prefix", "substring", "fuzzy"]


class SearchSuggestionsResponse(BaseModel):
    """Response envelope for GET /api/v1/search/suggestions."""

    query: str
    items: list[SearchSuggestionItem] = Field(default_factory=list)
    total: int = Field(ge=0)
