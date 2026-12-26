"""Phase 2 tests verifying NidaanKosha-100k-V1.0 ingestion, checksums, and manifests."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys

import pyarrow.parquet as pq


NIDAANKOSHA_DIR = (
    Path(__file__).resolve().parents[2]
    / "MediPulse_Clinical_Engine"
    / "datasets"
    / "nidaankosha"
)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def test_nidaankosha_shards_and_checksums_verified() -> None:
    checksum_manifest = json.loads(
        (NIDAANKOSHA_DIR / "manifests" / "checksum_manifest.json").read_text(encoding="utf-8")
    )
    assert checksum_manifest["commit_sha"] == "75406a1ee04bae25ff2bfeaedde951aefa4b16bc"

    total_rows = 0
    expected_cols = {
        "document_id",
        "age",
        "gender",
        "test_name",
        "display_ranges",
        "value",
        "unit",
        "specimen",
        "loinc",
    }

    for rel_path, meta in checksum_manifest["files"].items():
        shard_path = NIDAANKOSHA_DIR / rel_path
        assert shard_path.is_file()
        assert shard_path.stat().st_size == meta["size_bytes"]
        assert _sha256(shard_path) == meta["sha256"]

        pf = pq.ParquetFile(shard_path)
        assert expected_cols.issubset({f.name for f in pf.schema_arrow})
        total_rows += pf.metadata.num_rows

    assert total_rows == 6_844_304


def test_nidaankosha_metadata_validation_and_resumable_reuse() -> None:
    source_meta = json.loads(
        (NIDAANKOSHA_DIR / "metadata" / "source_metadata.json").read_text(encoding="utf-8")
    )
    assert source_meta["publisher"] == "Eka Care"
    assert source_meta["license"] == "CC BY-SA 4.0"
    assert source_meta["commit_sha"] == "75406a1ee04bae25ff2bfeaedde951aefa4b16bc"

    val_summary = json.loads(
        (NIDAANKOSHA_DIR / "metadata" / "validation_summary.json").read_text(encoding="utf-8")
    )
    assert val_summary["total_scanned_rows"] == 6_844_304
    assert val_summary["metadata_matches_scan"] is True
    assert val_summary["distinct_counts"]["distinct_document_ids"] == 100_000

    # Verify resumable download_shards reuses existing verified files without network
    sys.path.insert(0, str(NIDAANKOSHA_DIR))
    try:
        from ingest_nidaankosha import download_shards  # type: ignore[import-not-found]

        manifest = download_shards(NIDAANKOSHA_DIR)
        assert manifest["downloaded_files"] == 2
        assert all(f["reused_existing"] is True for f in manifest["files"])
    finally:
        sys.path.remove(str(NIDAANKOSHA_DIR))
