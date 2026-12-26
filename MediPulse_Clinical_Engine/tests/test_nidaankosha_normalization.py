"""Phase 4 tests for NidaanKosha normalization, mapping catalogs, and clinical safety."""

from __future__ import annotations

from pathlib import Path
import sys

import polars as pl
import pytest

MEDIPULSE_ROOT = Path(__file__).resolve().parents[1]
if str(MEDIPULSE_ROOT) not in sys.path:
    sys.path.insert(0, str(MEDIPULSE_ROOT))

from clinical_engine.data_access.nidaankosha.normalization import (  # noqa: E402  # pyright: ignore[reportMissingImports]
    MappingStatus,
    NidaanKoshaMappingRepository,
    NidaanKoshaMappingResolver,
    classify_lexical_variant,
    generate_normalization_audit,
    normalize_specimen,
    normalize_test_name,
    score_mapping_candidate,
)
from clinical_engine.pipeline.converters import convert_laboratory_value  # noqa: E402  # pyright: ignore[reportMissingImports]
from clinical_engine.pipeline.normalizer import UnitLexicalNormalizer  # noqa: E402  # pyright: ignore[reportMissingImports]


# ---------------------------------------------------------------------------
# 1. Test-name lexical normalization tests
# ---------------------------------------------------------------------------


def test_lexical_normalization_variants_and_distinct_qualifiers() -> None:
    assert normalize_test_name("  HEMOGLOBIN  ") == "hemoglobin"
    assert normalize_test_name("Glucose, Fasting - Serum") == "glucose fasting serum"
    assert normalize_test_name("HbA1c\u00a0(Glycated)") == "hba1c glycated"
    # Distinct clinical qualifiers must remain distinct
    assert normalize_test_name("Glucose Fasting") != normalize_test_name("Glucose Random")
    assert normalize_test_name("Bilirubin Total") != normalize_test_name("Bilirubin Direct")

    flags = classify_lexical_variant("  HbA1c (µmol)  ")
    assert flags["has_outer_whitespace"] is True
    assert flags["has_non_ascii"] is True
    assert flags["has_punctuation"] is True
    assert flags["is_mixed_or_upper_case"] is True
    assert normalize_specimen("  Blood ") == "blood"


# ---------------------------------------------------------------------------
# 2. Document-level independence, LOINC, ambiguous & conflicting tests
# ---------------------------------------------------------------------------


def test_document_level_independence_and_status_classification() -> None:
    # 5,000 rows in ONE document is NOT independent evidence -> UNVERIFIED_MAPPING
    status_one_doc, ev_one_doc = score_mapping_candidate(
        candidate_loinc="718-7",
        observation_count=5000,
        distinct_document_count=1,
        total_documents_for_name=1,
        distinct_loinc_count_for_name=1,
        top_unit_count=5000,
        top_specimen_count=5000,
    )
    assert status_one_doc == MappingStatus.UNVERIFIED_MAPPING
    assert ev_one_doc.distinct_document_count == 1

    # 50 independent documents with single LOINC -> EXACT_OBSERVED_MAPPING
    status_many_docs, ev_many = score_mapping_candidate(
        candidate_loinc="718-7",
        observation_count=50,
        distinct_document_count=50,
        total_documents_for_name=50,
        distinct_loinc_count_for_name=1,
        top_unit_count=48,
        top_specimen_count=50,
    )
    assert status_many_docs == MappingStatus.EXACT_OBSERVED_MAPPING
    assert ev_many.external_terminology_verified is False

    # Conflicting & ambiguous LOINCs
    status_conf, _ = score_mapping_candidate(
        candidate_loinc="718-7",
        observation_count=90,
        distinct_document_count=85,
        total_documents_for_name=100,
        distinct_loinc_count_for_name=3,
        top_unit_count=85,
        top_specimen_count=90,
    )
    assert status_conf == MappingStatus.CONFLICTING_MAPPING

    status_ambig, _ = score_mapping_candidate(
        candidate_loinc="718-7",
        observation_count=50,
        distinct_document_count=50,
        total_documents_for_name=100,
        distinct_loinc_count_for_name=2,
        top_unit_count=50,
        top_specimen_count=50,
    )
    assert status_ambig == MappingStatus.AMBIGUOUS_MAPPING

    # Malformed LOINC & missing LOINC
    status_bad, _ = score_mapping_candidate(
        candidate_loinc="NOT_A_LOINC",
        observation_count=100,
        distinct_document_count=100,
        total_documents_for_name=100,
        distinct_loinc_count_for_name=1,
        top_unit_count=100,
        top_specimen_count=100,
    )
    assert status_bad == MappingStatus.UNVERIFIED_MAPPING

    status_unmapped, _ = score_mapping_candidate(
        candidate_loinc=None,
        observation_count=10,
        distinct_document_count=10,
        total_documents_for_name=10,
        distinct_loinc_count_for_name=0,
        top_unit_count=0,
        top_specimen_count=10,
    )
    assert status_unmapped == MappingStatus.UNMAPPED


# ---------------------------------------------------------------------------
# 3. Synthetic catalog & resolver safety tests
# ---------------------------------------------------------------------------


def test_synthetic_resolver_preserves_originals_and_blocks_ambiguous(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    raw.mkdir(parents=True)

    # 30 docs with exact Hemoglobin -> 718-7, 4 docs with AmbigTest -> 2 LOINCs, 2 docs unmapped
    docs = [f"d{i}" for i in range(30)]
    df0 = pl.DataFrame(
        {
            "document_id": docs + ["a1", "a2", "a3", "a4", "u1", "u2"],
            "age": pl.Series([35] * 36, dtype=pl.Int64),
            "gender": ["male"] * 36,
            "test_name": ["Hemoglobin"] * 30 + ["Ambig Test"] * 4 + ["Unmapped Test"] * 2,
            "display_ranges": ["13.0-17.0"] * 36,
            "value": ["14.2"] * 36,
            "unit": ["g/dL"] * 30 + ["mg/dL"] * 6,
            "specimen": ["blood"] * 36,
            "loinc": ["718-7"] * 30 + ["1111-1", "1111-1", "2222-2", "2222-2", None, None],
        }
    )
    df1 = df0.head(1)
    df0.write_parquet(raw / "0000.parquet")
    df1.write_parquet(raw / "0001.parquet")

    repo = NidaanKoshaMappingRepository(dataset_dir=tmp_path)
    repo.build_all_catalogs()
    resolver = NidaanKoshaMappingResolver(repo)

    res_exact = resolver.resolve("  HEMOGLOBIN ", raw_unit="gm/dl")
    assert res_exact.original_label == "  HEMOGLOBIN "
    assert res_exact.original_unit == "gm/dl"
    assert res_exact.lexical_unit == "g/dL"
    assert res_exact.mapping_status == MappingStatus.EXACT_OBSERVED_MAPPING
    assert res_exact.selected_loinc == "718-7"

    res_ambig = resolver.resolve("Ambig Test", raw_unit="mg/dL")
    assert res_ambig.mapping_status == MappingStatus.AMBIGUOUS_MAPPING
    assert res_ambig.selected_loinc is None  # never auto-select ambiguous
    assert len(res_ambig.candidates) == 2

    res_unmapped = resolver.resolve("Unmapped Test", raw_unit=None)
    assert res_unmapped.mapping_status == MappingStatus.UNMAPPED
    assert res_unmapped.selected_loinc is None
    assert res_unmapped.lexical_unit is None

    res_unknown = resolver.resolve("Completely Unknown Marker XYZ", raw_unit="weird_unit")
    assert res_unknown.mapping_status == MappingStatus.UNMAPPED
    assert res_unknown.unit_lexical_error is not None

    res_bad_loinc = resolver.resolve("Hemoglobin", source_loinc="BAD_CODE", raw_unit="g/dL")
    assert res_bad_loinc.mapping_status == MappingStatus.UNVERIFIED_MAPPING
    assert res_bad_loinc.selected_loinc is None


# ---------------------------------------------------------------------------
# 4. Unit lexical & allowlisted conversion tests (zero SQLite)
# ---------------------------------------------------------------------------


def test_unit_lexical_and_allowlisted_conversions() -> None:
    assert UnitLexicalNormalizer.normalize_unit("µmol/L")[0] == "umol/L"
    assert UnitLexicalNormalizer.normalize_unit("10³/uL")[0] == "x10^3/uL"
    assert UnitLexicalNormalizer.normalize_unit("M/uL")[0] == "M/uL"
    assert UnitLexicalNormalizer.normalize_unit("nonexistent_unit")[0] is None

    conv = convert_laboratory_value(
        detected_value=48.0,
        incoming_unit="mmol/mol",
        standard_unit="%",
        conversion_type="HBA1C_IFCC_TO_NGSP",
        handler_name="HBA1C_IFCC_TO_NGSP",
        factor=None,
        formula_str="(0.09148 * val) + 2.152",
    )
    assert conv["conversion_applied"] is True
    assert conv["converted_value"] == 6.54

    with pytest.raises(ValueError):
        convert_laboratory_value(
            detected_value=10.0,
            incoming_unit="mg/dL",
            standard_unit="mmol/L",
            conversion_type="UNSUPPORTED",
            handler_name="UNKNOWN_HANDLER",
            factor=1.0,
            formula_str="x",
        )


# ---------------------------------------------------------------------------
# 5. Real 6.84M-Row NidaanKosha Normalization Catalog Integration Test
# ---------------------------------------------------------------------------


def test_real_nidaankosha_normalization_catalogs_and_resolver() -> None:
    repo = NidaanKoshaMappingRepository()
    assert repo.catalogs_exist() is True

    audit = generate_normalization_audit(repo)
    assert len(audit["specimen_catalog"]) == 12
    assert sum(r["total_observations"] for r in audit["mapping_status_breakdown"]) > 6_800_000

    resolver = NidaanKoshaMappingResolver(repo)
    res_hb = resolver.resolve("HEMOGLOBIN", raw_unit="gm/dL")
    assert res_hb.lexical_unit == "g/dL"
    assert res_hb.original_label == "HEMOGLOBIN"
    assert res_hb.external_terminology_verified is False
    assert len(res_hb.candidates) >= 1

    # Invalid LOINCs preserved in catalog
    invalid_loincs = repo.get_invalid_loincs(limit=10)
    assert len(invalid_loincs) == 1
