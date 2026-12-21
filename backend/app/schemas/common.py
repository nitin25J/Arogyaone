"""Shared Pydantic v2 schemas for pagination, provenance, and metadata envelopes."""

from datetime import date
from typing import Generic, TypeVar

from pydantic import BaseModel, Field


T = TypeVar("T")


class PaginationMeta(BaseModel):
    """Pagination metadata for collection endpoints."""

    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)
    total_items: int = Field(ge=0)
    total_pages: int = Field(ge=0)
    has_next: bool
    has_prev: bool


class ResponseMeta(BaseModel):
    """Provenance and dataset notice metadata attached to list responses."""

    source_ids: list[str] = Field(default_factory=list)
    notice: str | None = None


class PaginatedResponse(BaseModel, Generic[T]):
    """Standardized paginated list envelope."""

    items: list[T]
    pagination: PaginationMeta
    meta: ResponseMeta


class SourceSummary(BaseModel):
    """Embedded source provenance detail on single-resource endpoints."""

    source_id: str
    source_name: str
    original_url: str | None = None
    collection_date: date | None = None
    effective_date: date | None = None
    source_type: str
    pricing_scope: str | None = None
