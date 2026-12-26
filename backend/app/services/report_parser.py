"""Generic structural medical report parser (zero hardcoded biomarker dictionaries)."""

from __future__ import annotations

import re

from app.schemas.reports import (
    DiagnosticStatus,
    ExtractionDiagnostic,
    PageExtractionResult,
    ParsedObservation,
)


_DATE_RE = re.compile(
    r"\b(\d{4}-\d{2}-\d{2}|\d{2}[/-]\d{2}[/-]\d{4})\b"
)

_ROW_RE = re.compile(
    r"^\s*(?P<label>[A-Za-z0-9][A-Za-z0-9\s/().-]{1,64}?)\s*[:\-]?\s+"
    r"(?P<value>[<>≤≥]?\s*\d[\d,]*(?:\.+\d+)*)\s*"
    r"(?P<unit>(?:10\^[0-9]+/[A-Za-z0-9]+|[A-Za-zµμ%/][A-Za-z0-9/.\^µμ%²³]*))?"
    r"(?:\s+(?P<rest>.*))?$"
)

_RANGE_RE = re.compile(
    r"(\d[\d,]*(?:\.\d+)?\s*(?:[-–—]|\bto\b)\s*\d[\d,]*(?:\.\d+)?|(?:<=|>=|<|>|≤|≥)\s*\d[\d,]*(?:\.\d+)?)",
    re.IGNORECASE,
)
_FLAG_RE = re.compile(r"\b(high|low|normal|abnormal|critical|borderline)\b", re.IGNORECASE)
_HEADER_WORDS = {
    "date",
    "page",
    "report",
    "patient",
    "age",
    "sex",
    "gender",
    "sample",
    "lab",
    "ref",
    "reference",
    "specimen date",
    "collection date",
    "collected date",
    "report date",
    "reported date",
    "received date",
    "sample date",
    "date of birth",
    "dob",
    "patient name",
    "patient id",
    "sample id",
    "specimen id",
    "report id",
    "mrn",
    "uhid",
    "referring doctor",
    "referred by",
}
_MONTH_NAMES = {
    "jan", "january", "feb", "february", "mar", "march", "apr", "april",
    "may", "jun", "june", "jul", "july", "aug", "august", "sep", "sept",
    "september", "oct", "october", "nov", "november", "dec", "december",
}


def _extract_dates(text: str) -> list[str]:
    seen: list[str] = []
    for match in _DATE_RE.findall(text):
        if match not in seen:
            seen.append(match)
    return seen


def _normalize_label_key(label: str) -> str:
    return re.sub(r"\s+", " ", label.strip().lower().rstrip(":-"))


def _parse_strict_number(raw_val: str) -> tuple[float | None, str]:
    cleaned = raw_val.strip().lstrip("<>≤≥").strip().replace(",", "")
    if not cleaned:
        return None, "missing"
    if cleaned.count(".") > 1:
        return None, "invalid"
    try:
        return float(cleaned), "valid"
    except ValueError:
        return None, "invalid"


def parse_observations(
    pages: list[PageExtractionResult],
) -> tuple[list[ParsedObservation], list[str], list[ExtractionDiagnostic]]:
    """Parse raw biomarker rows, values, units, dates, and lab ranges generically."""
    observations: list[ParsedObservation] = []
    diagnostics: list[ExtractionDiagnostic] = []
    all_dates: list[str] = []

    for page in pages:
        page_dates = _extract_dates(page.text)
        for d in page_dates:
            if d not in all_dates:
                all_dates.append(d)
        observed_date = page_dates[0] if page_dates else (all_dates[0] if all_dates else None)

        for raw_line in page.text.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            match = _ROW_RE.match(line)
            if not match:
                continue

            raw_label = match.group("label").strip().rstrip(":-")
            label_key = _normalize_label_key(raw_label)
            if (
                label_key in _HEADER_WORDS
                or "patient identifier" in label_key
                or "patient id" in label_key
                or "patient name" in label_key
                or "specimen date" in label_key
                or "collection date" in label_key
                or "report date" in label_key
                or label_key.endswith(" age")
            ):
                continue

            raw_value = match.group("value").strip()
            raw_unit = match.group("unit").strip() if match.group("unit") else None
            # Exclude date-like metadata rows such as "Specimen Date: 01 December 2026"
            if raw_unit and raw_unit.lower().rstrip(".,") in _MONTH_NAMES and "date" in label_key:
                continue
            rest = (match.group("rest") or "").strip()

            numeric_value, value_status = _parse_strict_number(raw_value)
            range_match = _RANGE_RE.search(rest) if rest else None
            reference_range = range_match.group(1).strip() if range_match else None
            # Also handle cases where unit slot accidentally captured nothing and range sits in rest
            if reference_range is None and raw_unit and _RANGE_RE.search(raw_unit):
                reference_range = raw_unit
                raw_unit = None
            flag_match = _FLAG_RE.search(rest) if rest else None
            flag = flag_match.group(1).lower() if flag_match else None

            if value_status == "invalid":
                diagnostics.append(
                    ExtractionDiagnostic(
                        code=DiagnosticStatus.INVALID_VALUE,
                        severity="warning",
                        message=f"Invalid numeric value '{raw_value}' for '{raw_label}'.",
                        pages=[page.page_number],
                        detail={"raw_label": raw_label, "raw_value": raw_value},
                    )
                )

            observations.append(
                ParsedObservation(
                    raw_label=raw_label,
                    canonical_name=None,
                    is_known_biomarker=False,
                    raw_value=raw_value,
                    numeric_value=numeric_value,
                    value_status=value_status,  # type: ignore[arg-type]
                    raw_unit=raw_unit,
                    canonical_unit=None,
                    unit_status="missing" if not raw_unit else "unknown",
                    reference_range=reference_range,
                    flag=flag,
                    observed_date=observed_date,
                    page_number=page.page_number,
                    source_line=line,
                    confidence=page.average_confidence,
                )
            )

    return observations, all_dates, diagnostics
