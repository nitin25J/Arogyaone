"""Safe lexical normalization for NidaanKosha laboratory test names and specimens."""

from __future__ import annotations

import re
import unicodedata
from typing import Dict


_PUNCT_TO_SPACE_RE = re.compile(r"[,;:/\\|_(){}\[\]]+")
_MULTI_SPACE_RE = re.compile(r"\s+")


def normalize_test_name(raw_name: str | None) -> str:
    """
    Normalize a laboratory test name for lexical search without altering clinical meaning.
    Preserves qualifiers (e.g. fasting, random, total, direct, free, serum, urine).
    """
    if raw_name is None:
        return ""
    text = unicodedata.normalize("NFKC", str(raw_name)).strip().lower()
    if not text:
        return ""
    # Replace separator punctuation with spaces, keeping '+' and '-' inside tokens cautiously
    text = _PUNCT_TO_SPACE_RE.sub(" ", text)
    text = re.sub(r"\s*[-–—]+\s*", " ", text)
    text = _MULTI_SPACE_RE.sub(" ", text).strip()
    return text


def classify_lexical_variant(raw_name: str | None) -> Dict[str, bool]:
    """Identify lexical/typographic variations in an original test name."""
    if raw_name is None:
        return {
            "has_outer_whitespace": False,
            "has_non_ascii": False,
            "has_punctuation": False,
            "is_mixed_or_upper_case": False,
        }
    s = str(raw_name)
    return {
        "has_outer_whitespace": s != s.strip(),
        "has_non_ascii": any(ord(ch) > 127 for ch in s),
        "has_punctuation": bool(re.search(r"[^\w\s]", s)),
        "is_mixed_or_upper_case": s != s.lower(),
    }


def normalize_specimen(raw_specimen: str | None) -> str:
    """Normalize specimen text via NFKC, lowercase, and whitespace collapse."""
    if raw_specimen is None:
        return ""
    text = unicodedata.normalize("NFKC", str(raw_specimen)).strip().lower()
    return _MULTI_SPACE_RE.sub(" ", text)
