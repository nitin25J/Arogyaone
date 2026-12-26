"""Phase 9 unit & safety tests for report-specific reference-range comparison."""

from __future__ import annotations

from app.services.reference_range_comparator import (
    REPORT_RANGE_PROVENANCE,
    compare_against_reported_range,
)


def test_numeric_and_decimal_ranges() -> None:
    res = compare_against_reported_range(14.2, "g/dL", "12 - 16")
    assert res.comparison_status == "WITHIN_REPORTED_RANGE"
    assert res.lower_bound == 12.0
    assert res.upper_bound == 16.0
    assert res.provenance == REPORT_RANGE_PROVENANCE

    res_en_dash = compare_against_reported_range(3.5, "10*3/uL", "4.0–10.0")
    assert res_en_dash.comparison_status == "BELOW_REPORTED_RANGE"

    res_high = compare_against_reported_range(2.9, "mg/dL", "0.5 - 2.5")
    assert res_high.comparison_status == "ABOVE_REPORTED_RANGE"


def test_one_sided_thresholds_and_inclusivity() -> None:
    assert compare_against_reported_range(4.9, "mg/dL", "< 5.0").comparison_status == "WITHIN_REPORTED_RANGE"
    assert compare_against_reported_range(5.0, "mg/dL", "< 5.0").comparison_status == "ABOVE_REPORTED_RANGE"
    assert compare_against_reported_range(100.0, "mg/dL", "<= 100").comparison_status == "WITHIN_REPORTED_RANGE"
    assert compare_against_reported_range(40.0, "U/L", "> 40").comparison_status == "BELOW_REPORTED_RANGE"
    assert compare_against_reported_range(60.0, "mL/min", ">= 60").comparison_status == "WITHIN_REPORTED_RANGE"


def test_missing_ambiguous_and_inverted_ranges() -> None:
    assert compare_against_reported_range(14.2, "g/dL", None).comparison_status == "RANGE_NOT_AVAILABLE"
    assert compare_against_reported_range(14.2, "g/dL", "   ").comparison_status == "RANGE_NOT_AVAILABLE"
    assert compare_against_reported_range(14.2, "g/dL", "Normal adult").comparison_status == "RANGE_PARSE_FAILED"
    assert compare_against_reported_range(14.2, "g/dL", "16 - 12").comparison_status == "RANGE_PARSE_FAILED"


def test_unit_mismatch_and_missing_value() -> None:
    assert compare_against_reported_range(142.0, "g/L", "12 - 16 g/dL").comparison_status == "UNIT_MISMATCH"
    assert compare_against_reported_range(None, "g/dL", "12 - 16").comparison_status == "COMPARISON_UNAVAILABLE"


def test_negative_values_supported() -> None:
    assert compare_against_reported_range(-1.5, "mmol/L", "-2.0 - 2.0").comparison_status == "WITHIN_REPORTED_RANGE"
    assert compare_against_reported_range(-3.0, "mmol/L", "-2.0 - 2.0").comparison_status == "BELOW_REPORTED_RANGE"
