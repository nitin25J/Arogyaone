"""Filter and pagination validation helpers for NidaanKosha queries."""

from __future__ import annotations

from clinical_engine.data_access.nidaankosha.exceptions import NidaanKoshaValidationError
from clinical_engine.data_access.nidaankosha.schema import NIDAANKOSHA_COLUMNS


MAX_QUERY_LIMIT = 5000


def validate_limit_offset(limit: int, offset: int, *, max_limit: int = MAX_QUERY_LIMIT) -> tuple[int, int]:
    """Ensure bounded result collection and non-negative pagination offsets."""
    if not isinstance(limit, int) or limit < 1 or limit > max_limit:
        raise NidaanKoshaValidationError(
            f"limit must be an integer between 1 and {max_limit} (got {limit!r})."
        )
    if not isinstance(offset, int) or offset < 0:
        raise NidaanKoshaValidationError(
            f"offset must be a non-negative integer (got {offset!r})."
        )
    return limit, offset


def validate_non_empty_string(value: str, field_name: str) -> str:
    """Validate and strip string filter inputs."""
    if not isinstance(value, str) or not value.strip():
        raise NidaanKoshaValidationError(f"{field_name} must be a non-empty string.")
    return value.strip()


def validate_columns(columns: list[str] | tuple[str, ...] | None) -> list[str] | None:
    """Validate requested column projection against known NidaanKosha columns."""
    if columns is None:
        return None
    cleaned = [str(c).strip() for c in columns]
    if not cleaned:
        raise NidaanKoshaValidationError("columns projection cannot be empty.")
    invalid = [c for c in cleaned if c not in NIDAANKOSHA_COLUMNS]
    if invalid:
        raise NidaanKoshaValidationError(f"Unknown NidaanKosha columns: {invalid}")
    return cleaned
