"""Shared provenance, database-backed pricing scope, and currency normalization helpers."""

from __future__ import annotations

from typing import Literal

from app.models import Source
from app.schemas.common import SourceSummary


PricingScopeStatus = Literal["verified", "unknown_unavailable"]


def resolve_pricing_scope(src: Source | None) -> tuple[str | None, PricingScopeStatus]:
    """Derive pricing scope strictly from a Source row without fabricating defaults."""
    if src is not None and src.pricing_scope is not None:
        cleaned = src.pricing_scope.strip()
        if cleaned:
            return cleaned, "verified"
    return None, "unknown_unavailable"


def normalize_currency(raw: str | None) -> str | None:
    """Normalize a database currency code, returning None when missing/blank."""
    if raw is None:
        return None
    cleaned = raw.strip().upper()
    return cleaned if cleaned else None


def to_source_summary(src: Source) -> SourceSummary:
    """Build a SourceSummary schema from a SQLAlchemy Source model."""
    scope, _ = resolve_pricing_scope(src)
    return SourceSummary(
        source_id=src.source_id,
        source_name=src.source_name,
        original_url=src.original_url,
        collection_date=src.collection_date,
        effective_date=src.effective_date,
        source_type=src.source_type,
        pricing_scope=scope,
    )
