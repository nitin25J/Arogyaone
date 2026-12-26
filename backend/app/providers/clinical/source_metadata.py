"""Data freshness, licensing metadata, provenance, and multi-source conflict checks."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Callable, TypeVar

from pydantic import BaseModel, Field


T = TypeVar("T")


class DataValidationStatus(str, Enum):
    """Lifecycle validation status for externally retrieved clinical data."""

    CURRENT_VERIFIED = "CURRENT_VERIFIED"
    EXPIRED = "EXPIRED"
    UNAVAILABLE = "UNAVAILABLE"
    UNVERIFIED = "UNVERIFIED"
    CONFLICTING = "CONFLICTING"


class SourceProvenance(BaseModel):
    """Provenance, freshness, and licensing metadata attached to every external record."""

    source_name: str
    source_url: str
    source_version: str
    effective_date: str | None = None
    retrieved_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    expires_at: datetime | None = None
    validation_status: DataValidationStatus = DataValidationStatus.UNVERIFIED
    license_name: str
    commercial_use_allowed: bool = False


def evaluate_freshness(
    provenance: SourceProvenance,
    *,
    now: datetime | None = None,
) -> DataValidationStatus:
    """Validate whether an external clinical record is current, expired, or unverified."""
    if provenance.validation_status in (
        DataValidationStatus.UNAVAILABLE,
        DataValidationStatus.UNVERIFIED,
        DataValidationStatus.CONFLICTING,
    ):
        return provenance.validation_status

    current_time = now or datetime.now(timezone.utc)
    if provenance.expires_at is not None:
        exp = provenance.expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if current_time >= exp:
            return DataValidationStatus.EXPIRED

    return DataValidationStatus.CURRENT_VERIFIED


def resolve_multi_source_consensus(
    candidates: list[tuple[T, SourceProvenance]],
    *,
    fingerprint_fn: Callable[[T], object],
    now: datetime | None = None,
) -> tuple[DataValidationStatus, T | None, list[SourceProvenance], str | None]:
    """
    Evaluate multiple external provider responses without arbitrary tie-breaking.
    Rejects expired/unverified records and flags disagreements as CONFLICTING.
    """
    if not candidates:
        return DataValidationStatus.UNAVAILABLE, None, [], "No external clinical data returned."

    verified: list[tuple[T, SourceProvenance]] = []
    all_provenance: list[SourceProvenance] = []

    for record, prov in candidates:
        status = evaluate_freshness(prov, now=now)
        updated_prov = prov.model_copy(update={"validation_status": status})
        all_provenance.append(updated_prov)
        if status == DataValidationStatus.CURRENT_VERIFIED:
            verified.append((record, updated_prov))

    if not verified:
        statuses = {p.validation_status for p in all_provenance}
        if DataValidationStatus.EXPIRED in statuses:
            return (
                DataValidationStatus.EXPIRED,
                None,
                all_provenance,
                "Retrieved external clinical reference data is expired.",
            )
        return (
            DataValidationStatus.UNVERIFIED,
            None,
            all_provenance,
            "No current verified external clinical reference data available.",
        )

    fingerprints = {fingerprint_fn(rec) for rec, _ in verified}
    if len(fingerprints) > 1:
        return (
            DataValidationStatus.CONFLICTING,
            None,
            all_provenance,
            "Conflicting clinical reference data returned by external providers.",
        )

    return DataValidationStatus.CURRENT_VERIFIED, verified[0][0], all_provenance, None
