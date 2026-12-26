"""Phase 3 tests for NidaanKosha Polars LazyFrame repository and query service."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import sys

import polars as pl
import psutil
import pytest

MEDIPULSE_ROOT = Path(__file__).resolve().parents[1]
if str(MEDIPULSE_ROOT) not in sys.path:
    sys.path.insert(0, str(MEDIPULSE_ROOT))

from clinical_engine.data_access.nidaankosha import (  # noqa: E402
    NidaanKoshaQueryService,
    NidaanKoshaRepository,
    NidaanKoshaStorageError,
    NidaanKoshaValidationError,
)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


@pytest.fixture(scope="module")
def synthetic_dataset_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Create a synthetic two-shard Parquet dataset covering nulls, qualitative values, duplicates, and invalid LOINCs."""
    root = tmp_path_factory.mktemp("nidaankosha_synth")
    raw = root / "raw"
    raw.mkdir(parents=True)

    df0 = pl.DataFrame(
        {
            "document_id": ["doc_a", "doc_a", "doc_b", "doc_c"],
            "age": pl.Series([35, 35, 62, 28], dtype=pl.Int64),
            "gender": ["M", "M", "F", "F"],
            "test_name": ["Hemoglobin", "Glucose Fasting", "Urine Culture", "Hemoglobin"],
            "display_ranges": ["13.0-17.0", "70-99", None, "12.0-16.0"],
            "value": ["14.2", "<5", "Negative", "14.2"],
            "unit": ["g/dL", "mg/dL", None, "g/dL"],
            "specimen": ["Blood", "Plasma", "Urine", "Blood"],
            "loinc": ["718-7", "1558-6", "INVALID_LOINC", "718-7"],
        }
    )
    df1 = pl.DataFrame(
        {
            "document_id": ["doc_c", "doc_d", "doc_d"],
            "age": pl.Series([28, 45, 45], dtype=pl.Int64),
            "gender": ["F", "M", "M"],
            "test_name": ["Hemoglobin", "HbA1c", "TSH"],
            "display_ranges": ["12.0-16.0", "4.0-5.6", "0.4-4.0"],
            "value": ["14.2", "Positive", "2.1"],
            "unit": ["g/dL", None, "uIU/mL"],
            "specimen": ["Blood", "Blood", "Serum"],
            "loinc": ["718-7", None, "3016-3"],
        }
    )
    df0.write_parquet(raw / "0000.parquet")
    df1.write_parquet(raw / "0001.parquet")
    return root


# ---------------------------------------------------------------------------
# 1. Storage & Error Handling Tests (Synthetic)
# ---------------------------------------------------------------------------


def test_missing_and_corrupted_shard_handling(tmp_path: Path) -> None:
    empty_dir = tmp_path / "missing_raw"
    with pytest.raises(NidaanKoshaStorageError):
        NidaanKoshaRepository(dataset_dir=empty_dir)

    corrupt_dir = tmp_path / "corrupt_raw"
    (corrupt_dir / "raw").mkdir(parents=True)
    (corrupt_dir / "raw" / "0000.parquet").write_bytes(b"not a parquet file")
    (corrupt_dir / "raw" / "0001.parquet").write_bytes(b"not a parquet file")
    with pytest.raises(NidaanKoshaStorageError):
        NidaanKoshaRepository(dataset_dir=corrupt_dir)


def test_synthetic_data_quality_filters_pagination_and_bounds(synthetic_dataset_dir: Path) -> None:
    repo = NidaanKoshaRepository(dataset_dir=synthetic_dataset_dir)
    qs = NidaanKoshaQueryService(repo)

    assert repo.get_total_readings() == 7
    assert repo.get_distinct_document_count() == 4
    assert isinstance(repo._reader.scan_lazy(), pl.LazyFrame)

    # Qualitative values preserved (<5, Negative, Positive) & invalid LOINC preserved
    qual = repo.search_by_test_name("Urine Culture", exact=True)
    assert len(qual) == 1
    assert qual[0]["value"] == "Negative"
    assert qual[0]["unit"] is None
    assert qual[0]["loinc"] == "INVALID_LOINC"

    # Exact vs approximate test-name search
    exact_hb = repo.search_by_test_name("Hemoglobin", exact=True)
    assert len(exact_hb) == 3  # includes duplicate doc_c Hemoglobin rows
    approx_gl = repo.search_by_test_name("glucose", exact=False)
    assert len(approx_gl) == 1
    assert approx_gl[0]["value"] == "<5"

    # Multi-filter + pagination
    page1 = repo.query_observations(loinc="718-7", gender="F", limit=1, offset=0)
    page2 = repo.query_observations(loinc="718-7", gender="F", limit=1, offset=1)
    assert len(page1) == 1 and len(page2) == 1

    # Validation bounds
    with pytest.raises(NidaanKoshaValidationError):
        repo.search_by_loinc("718-7", limit=99999)
    with pytest.raises(NidaanKoshaValidationError):
        repo.filter_by_age(min_age=50, max_age=20)

    # Missing value & doc stats
    missing = qs.missing_value_analysis()
    assert missing["unit"] == 2
    assert missing["loinc"] == 1


# ---------------------------------------------------------------------------
# 2. Real 6.84M-Row NidaanKosha Integration, Performance & Checksum Tests
# ---------------------------------------------------------------------------


def test_real_nidaankosha_repository_queries_performance_and_checksums() -> None:
    repo = NidaanKoshaRepository()
    qs = NidaanKoshaQueryService(repo)
    proc = psutil.Process(os.getpid())

    # Verify metadata & initial checksums
    meta = repo.get_dataset_metadata()
    assert meta.publisher == "Eka Care"
    assert meta.license == "CC BY-SA 4.0"
    assert meta.verified_row_count == 6_844_304
    assert repo.get_total_readings() == 6_844_304
    assert repo.get_distinct_document_count() == 100_000

    # LOINC lookup (718-7 = Hemoglobin)
    loinc_rows = repo.search_by_loinc("718-7", limit=5, offset=0)
    assert len(loinc_rows) == 5
    assert all(r["loinc"] == "718-7" for r in loinc_rows)
    assert repo.last_query_telemetry["duration_seconds"] < 15.0

    # Document lookup from real dataset
    doc_id = loinc_rows[0]["document_id"]
    doc_rows = repo.get_readings_by_document_id(doc_id, limit=500)
    assert len(doc_rows) >= 1
    assert all(r["document_id"] == doc_id for r in doc_rows)

    # Unit, specimen, age, gender filters
    assert len(repo.search_by_unit("g/dL", limit=5)) == 5
    specimens = repo.get_distinct_specimens(limit=20)
    assert len(specimens) == 12
    assert len(repo.search_by_specimen(specimens[0], limit=5)) == 5
    assert len(repo.filter_by_age(min_age=30, max_age=35, limit=5)) == 5
    assert len(repo.filter_by_gender("Female", limit=5)) <= 5

    # Distinct lists bounded
    assert len(repo.get_distinct_loinc_values(limit=10)) == 10
    assert len(repo.get_distinct_test_names(limit=10)) == 10
    assert len(repo.get_distinct_units(limit=10)) == 10

    # QueryService analytics across 6.84M rows
    unit_dist = qs.unit_distribution_analysis(loinc="718-7", top_n=10)
    assert len(unit_dist) >= 1
    age_dist = qs.age_distribution_analysis()
    assert age_dist["min_age"] >= 0
    doc_stats = qs.document_level_statistics()
    assert doc_stats["distinct_documents"] == 100_000

    # Concurrent read safety
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [
            pool.submit(repo.search_by_loinc, "718-7", limit=5),
            pool.submit(repo.search_by_unit, "mg/dL", limit=5),
            pool.submit(repo.filter_by_age, min_age=40, max_age=50, limit=5),
        ]
        for fut in futures:
            assert len(fut.result()) == 5

    peak_rss_mb = proc.memory_info().rss / (1024 * 1024)
    assert peak_rss_mb < 3072.0, f"Peak RSS too high: {peak_rss_mb:.1f} MB"

    # Verify original Parquet SHA-256 checksums remain unchanged
    checksum_manifest = json.loads(
        (repo._reader.dataset_dir / "manifests" / "checksum_manifest.json").read_text(encoding="utf-8")
    )
    for rel_path, info in checksum_manifest["files"].items():
        assert _sha256(repo._reader.dataset_dir / rel_path) == info["sha256"]
