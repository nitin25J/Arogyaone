"""Explainable document-level mapping status and evidence scoring."""

from __future__ import annotations

from dataclasses import dataclass, asdict
from enum import Enum
import math
import re
from typing import Any, Dict


_LOINC_RE = re.compile(r"^\d+-\d+$")


class MappingStatus(str, Enum):
    """Dataset mapping evidence classification (not clinical truth)."""

    EXACT_OBSERVED_MAPPING = "EXACT_OBSERVED_MAPPING"
    HIGH_CONSISTENCY_CANDIDATE = "HIGH_CONSISTENCY_CANDIDATE"
    AMBIGUOUS_MAPPING = "AMBIGUOUS_MAPPING"
    CONFLICTING_MAPPING = "CONFLICTING_MAPPING"
    UNVERIFIED_MAPPING = "UNVERIFIED_MAPPING"
    UNMAPPED = "UNMAPPED"


@dataclass(frozen=True)
class MappingEvidence:
    """Transparent evidence components backing a test-name-to-LOINC assessment."""

    observation_count: int
    distinct_document_count: int
    total_documents_for_name: int
    proportion_of_documents: float
    distinct_loinc_count_for_name: int
    valid_loinc_format: bool
    unit_consistency_ratio: float
    specimen_consistency_ratio: float
    external_terminology_verified: bool
    confidence_score: float
    rationale: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def is_valid_loinc_format(loinc: str | None) -> bool:
    if not loinc:
        return False
    return bool(_LOINC_RE.match(loinc.strip()))


def score_mapping_candidate(
    *,
    candidate_loinc: str | None,
    observation_count: int,
    distinct_document_count: int,
    total_documents_for_name: int,
    distinct_loinc_count_for_name: int,
    top_unit_count: int,
    top_specimen_count: int,
    external_terminology_verified: bool = False,
) -> tuple[MappingStatus, MappingEvidence]:
    """
    Compute explainable document-level mapping status and confidence score.
    Never treats repeated rows inside a single document as independent evidence.
    """
    if not candidate_loinc or not str(candidate_loinc).strip():
        ev = MappingEvidence(
            observation_count=observation_count,
            distinct_document_count=distinct_document_count,
            total_documents_for_name=total_documents_for_name,
            proportion_of_documents=0.0,
            distinct_loinc_count_for_name=distinct_loinc_count_for_name,
            valid_loinc_format=False,
            unit_consistency_ratio=0.0,
            specimen_consistency_ratio=0.0,
            external_terminology_verified=False,
            confidence_score=0.0,
            rationale="No LOINC code observed for this test name in the dataset.",
        )
        return MappingStatus.UNMAPPED, ev

    loinc_clean = str(candidate_loinc).strip()
    valid_fmt = is_valid_loinc_format(loinc_clean)
    doc_share = (
        round(distinct_document_count / total_documents_for_name, 4)
        if total_documents_for_name > 0
        else 0.0
    )
    unit_ratio = round(top_unit_count / observation_count, 4) if observation_count > 0 else 0.0
    spec_ratio = round(top_specimen_count / observation_count, 4) if observation_count > 0 else 0.0

    # Document independence factor: saturates smoothly around 100 independent reports
    doc_strength = min(1.0, math.log1p(distinct_document_count) / math.log1p(100))
    raw_conf = (0.45 * doc_share) + (0.30 * doc_strength) + (0.15 * unit_ratio) + (0.10 * spec_ratio)
    confidence = round(max(0.0, min(1.0, raw_conf)), 4)

    if not valid_fmt:
        ev = MappingEvidence(
            observation_count=observation_count,
            distinct_document_count=distinct_document_count,
            total_documents_for_name=total_documents_for_name,
            proportion_of_documents=doc_share,
            distinct_loinc_count_for_name=distinct_loinc_count_for_name,
            valid_loinc_format=False,
            unit_consistency_ratio=unit_ratio,
            specimen_consistency_ratio=spec_ratio,
            external_terminology_verified=external_terminology_verified,
            confidence_score=min(confidence, 0.25),
            rationale=f"Malformed LOINC format '{loinc_clean}'; kept unverified.",
        )
        return MappingStatus.UNVERIFIED_MAPPING, ev

    if distinct_loinc_count_for_name > 1:
        if doc_share >= 0.80 and distinct_document_count >= 5:
            status = MappingStatus.CONFLICTING_MAPPING
            rationale = (
                f"Dominant LOINC {loinc_clean} ({doc_share:.1%} of docs) conflicts with "
                f"{distinct_loinc_count_for_name - 1} other observed LOINC(s)."
            )
        else:
            status = MappingStatus.AMBIGUOUS_MAPPING
            rationale = (
                f"Multiple LOINC codes ({distinct_loinc_count_for_name}) observed without "
                f"clear consensus (share {doc_share:.1%})."
            )
    elif distinct_document_count >= 25 and doc_share >= 0.95 and unit_ratio >= 0.70:
        status = MappingStatus.EXACT_OBSERVED_MAPPING
        rationale = (
            f"Single valid LOINC {loinc_clean} observed consistently across "
            f"{distinct_document_count} independent documents."
        )
    elif distinct_document_count >= 5 and doc_share >= 0.90:
        status = MappingStatus.HIGH_CONSISTENCY_CANDIDATE
        rationale = (
            f"Single valid LOINC {loinc_clean} observed across "
            f"{distinct_document_count} documents; candidate awaiting external verification."
        )
    else:
        status = MappingStatus.UNVERIFIED_MAPPING
        rationale = (
            f"Low independent document support ({distinct_document_count} docs); "
            "requires external terminology verification."
        )

    ev = MappingEvidence(
        observation_count=observation_count,
        distinct_document_count=distinct_document_count,
        total_documents_for_name=total_documents_for_name,
        proportion_of_documents=doc_share,
        distinct_loinc_count_for_name=distinct_loinc_count_for_name,
        valid_loinc_format=True,
        unit_consistency_ratio=unit_ratio,
        specimen_consistency_ratio=spec_ratio,
        external_terminology_verified=external_terminology_verified,
        confidence_score=confidence,
        rationale=rationale,
    )
    return status, ev
