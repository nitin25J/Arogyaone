"""Stateless report-specific reference-range parser and comparator (Phase 9).

Compares an uploaded observation strictly against the printed reference range
extracted from the SAME uploaded report. Never uses NidaanKosha display_ranges,
never invents missing bounds, and never performs unverified unit conversions.
"""

from __future__ import annotations

import re
from typing import Literal

from app.schemas.reports import ReportRangeComparisonSchema

REPORT_RANGE_PROVENANCE = "Source: Uploaded report printed range — informational only"

ComparisonStatus = Literal[
    "WITHIN_REPORTED_RANGE",
    "BELOW_REPORTED_RANGE",
    "ABOVE_REPORTED_RANGE",
    "RANGE_NOT_AVAILABLE",
    "RANGE_PARSE_FAILED",
    "UNIT_MISMATCH",
    "COMPARISON_UNAVAILABLE",
]

_NUM = r"[-+]?\d[\d,]*(?:\.\d+)?"
_UNIT_TAIL = r"(?:\s+([A-Za-zµμ%/^*][A-Za-z0-9µμ%/^*.\-\s]{0,24}))?"

_BETWEEN_RE = re.compile(
    rf"^\s*\(?\s*({_NUM})\s*(?:-|–|—|\bto\b)\s*({_NUM})\s*\)?{_UNIT_TAIL}\s*$",
    re.IGNORECASE,
)
_ONE_SIDED_RE = re.compile(
    rf"^\s*\(?\s*(<=|>=|<|>|≤|≥)\s*({_NUM})\s*\)?{_UNIT_TAIL}\s*$",
    re.IGNORECASE,
)


def _normalize_unit_key(unit: str | None) -> str | None:
    if unit is None:
        return None
    cleaned = " ".join(unit.strip().split())
    return cleaned.lower() if cleaned else None


def parse_reported_range(
    range_text: str | None,
) -> tuple[float | None, float | None, bool | None, bool | None, str | None, bool]:
    """
    Parse a printed laboratory reference range string.
    Returns (lower, upper, lower_inclusive, upper_inclusive, range_unit, parsed_ok).
    """
    if range_text is None or not range_text.strip():
        return None, None, None, None, None, False

    raw = range_text.strip()

    m = _BETWEEN_RE.match(raw)
    if m:
        low = float(m.group(1).replace(",", ""))
        high = float(m.group(2).replace(",", ""))
        if low > high:
            return None, None, None, None, None, False
        unit = m.group(3).strip() if m.group(3) else None
        return low, high, True, True, unit, True

    m2 = _ONE_SIDED_RE.match(raw)
    if m2:
        op = m2.group(1)
        val = float(m2.group(2).replace(",", ""))
        unit = m2.group(3).strip() if m2.group(3) else None
        if op in ("<", "<=", "≤"):
            return None, val, None, op in ("<=", "≤"), unit, True
        if op in (">", ">=", "≥"):
            return val, None, op in (">=", "≥"), None, unit, True

    return None, None, None, None, None, False


def compare_against_reported_range(
    numeric_value: float | None,
    observation_unit: str | None,
    reference_range_text: str | None,
) -> ReportRangeComparisonSchema:
    """Compare an observation value strictly against the same report's printed range."""
    if reference_range_text is None or not reference_range_text.strip():
        return ReportRangeComparisonSchema(
            original_range_text=reference_range_text,
            comparison_status="RANGE_NOT_AVAILABLE",
            provenance=REPORT_RANGE_PROVENANCE,
        )

    low, high, low_inc, high_inc, range_unit, parsed_ok = parse_reported_range(
        reference_range_text
    )
    if not parsed_ok:
        return ReportRangeComparisonSchema(
            original_range_text=reference_range_text,
            comparison_status="RANGE_PARSE_FAILED",
            provenance=REPORT_RANGE_PROVENANCE,
        )

    if numeric_value is None:
        return ReportRangeComparisonSchema(
            original_range_text=reference_range_text,
            lower_bound=low,
            upper_bound=high,
            lower_inclusive=low_inc,
            upper_inclusive=high_inc,
            range_unit=range_unit,
            comparison_status="COMPARISON_UNAVAILABLE",
            provenance=REPORT_RANGE_PROVENANCE,
        )

    obs_unit_key = _normalize_unit_key(observation_unit)
    rng_unit_key = _normalize_unit_key(range_unit)
    if obs_unit_key is not None and rng_unit_key is not None and obs_unit_key != rng_unit_key:
        return ReportRangeComparisonSchema(
            original_range_text=reference_range_text,
            lower_bound=low,
            upper_bound=high,
            lower_inclusive=low_inc,
            upper_inclusive=high_inc,
            range_unit=range_unit,
            comparison_status="UNIT_MISMATCH",
            provenance=REPORT_RANGE_PROVENANCE,
        )

    below = (
        low is not None
        and (numeric_value < low if low_inc else numeric_value <= low)
    )
    above = (
        high is not None
        and (numeric_value > high if high_inc else numeric_value >= high)
    )

    if below:
        status: ComparisonStatus = "BELOW_REPORTED_RANGE"
    elif above:
        status = "ABOVE_REPORTED_RANGE"
    else:
        status = "WITHIN_REPORTED_RANGE"

    return ReportRangeComparisonSchema(
        original_range_text=reference_range_text,
        lower_bound=low,
        upper_bound=high,
        lower_inclusive=low_inc,
        upper_inclusive=high_inc,
        range_unit=range_unit,
        comparison_status=status,
        provenance=REPORT_RANGE_PROVENANCE,
    )
