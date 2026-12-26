"""Memory-efficient NidaanKosha-100k-V1.0 ingestion and PyArrow batch validation utility."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import time
from typing import Any

from huggingface_hub import hf_hub_download
import psutil
import pyarrow.parquet as pq


REPO_ID = "ekacare/NidaanKosha-100k-V1.0"
REPO_URL = "https://huggingface.co/datasets/ekacare/NidaanKosha-100k-V1.0"
BRANCH_REF = "refs/convert/parquet"
PINNED_COMMIT_SHA = "75406a1ee04bae25ff2bfeaedde951aefa4b16bc"
LICENSE_ID = "CC BY-SA 4.0"
PUBLISHER = "Eka Care"
BATCH_SIZE = 50_000

SHARDS: tuple[dict[str, Any], ...] = (
    {
        "repo_path": "default/train/0000.parquet",
        "local_name": "0000.parquet",
        "expected_bytes": 87839466,
        "expected_sha256": "a55637e03e5960aec43b092efc657f0b91a0e8c16703d7d8bb0349ccdcdc0276",
    },
    {
        "repo_path": "default/train/0001.parquet",
        "local_name": "0001.parquet",
        "expected_bytes": 87777017,
        "expected_sha256": "178bccdcbb56752d371273bd7b88aca9dd35d2291719e2c114ae9e24851a4168",
    },
)

EXPECTED_COLUMNS = (
    "document_id",
    "age",
    "gender",
    "test_name",
    "display_ranges",
    "value",
    "unit",
    "specimen",
    "loinc",
)

_LOINC_RE = re.compile(r"^\d+-\d+$")
_NUMERIC_RE = re.compile(r"^[+-]?(?:\d+\.?\d*|\.\d+)$")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _hash64(text: str) -> int:
    return int.from_bytes(hashlib.blake2b(text.encode("utf-8", errors="replace"), digest_size=8).digest(), "little")


def download_shards(base_dir: Path) -> dict[str, Any]:
    raw_dir = base_dir / "raw"
    cache_dir = base_dir / ".hf_cache"
    raw_dir.mkdir(parents=True, exist_ok=True)
    cache_dir.mkdir(parents=True, exist_ok=True)

    disk_before = shutil.disk_usage(base_dir).free
    started_at = datetime.now(timezone.utc).isoformat()
    t0 = time.perf_counter()

    total_expected_bytes = sum(s["expected_bytes"] for s in SHARDS)
    downloaded_bytes = 0
    file_records: list[dict[str, Any]] = []

    for idx, shard in enumerate(SHARDS, start=1):
        dest_path = raw_dir / shard["local_name"]
        reused = False

        if dest_path.is_file() and dest_path.stat().st_size == shard["expected_bytes"]:
            existing_sha = sha256_file(dest_path)
            if existing_sha == shard["expected_sha256"]:
                reused = True
                actual_sha = existing_sha
                actual_bytes = dest_path.stat().st_size
                print(f"[{idx}/{len(SHARDS)}] Verified existing {shard['local_name']} ({actual_bytes:,} bytes)")
            else:
                print(f"[{idx}/{len(SHARDS)}] Checksum mismatch on existing {shard['local_name']}, re-downloading...")

        if not reused:
            print(f"[{idx}/{len(SHARDS)}] Downloading {shard['repo_path']} @ {PINNED_COMMIT_SHA[:7]}...")
            cached_file = Path(
                hf_hub_download(
                    repo_id=REPO_ID,
                    repo_type="dataset",
                    revision=PINNED_COMMIT_SHA,
                    filename=shard["repo_path"],
                    cache_dir=str(cache_dir),
                )
            )
            tmp_dest = raw_dir / f".{shard['local_name']}.tmp"
            shutil.copy2(cached_file, tmp_dest)
            actual_bytes = tmp_dest.stat().st_size
            actual_sha = sha256_file(tmp_dest)
            if actual_bytes != shard["expected_bytes"] or actual_sha != shard["expected_sha256"]:
                tmp_dest.unlink(missing_ok=True)
                raise RuntimeError(
                    f"Integrity check failed for {shard['local_name']}: "
                    f"bytes={actual_bytes}/{shard['expected_bytes']} sha={actual_sha}"
                )
            os.replace(tmp_dest, dest_path)
            print(f"[{idx}/{len(SHARDS)}] Downloaded & verified {shard['local_name']} ({actual_bytes:,} bytes)")

        downloaded_bytes += actual_bytes
        file_records.append(
            {
                "repo_path": shard["repo_path"],
                "local_path": f"raw/{shard['local_name']}",
                "size_bytes": actual_bytes,
                "sha256": actual_sha,
                "verified": True,
                "reused_existing": reused,
            }
        )

    duration_s = round(time.perf_counter() - t0, 3)
    completed_at = datetime.now(timezone.utc).isoformat()
    disk_after = shutil.disk_usage(base_dir).free

    return {
        "repository": REPO_ID,
        "repository_url": REPO_URL,
        "branch_ref": BRANCH_REF,
        "commit_sha": PINNED_COMMIT_SHA,
        "download_started_at": started_at,
        "download_completed_at": completed_at,
        "download_duration_seconds": duration_s,
        "total_expected_files": len(SHARDS),
        "downloaded_files": len(file_records),
        "total_expected_bytes": total_expected_bytes,
        "downloaded_bytes": downloaded_bytes,
        "disk_free_before_bytes": disk_before,
        "disk_free_after_bytes": disk_after,
        "files": file_records,
    }


def _is_missing(val: Any) -> bool:
    if val is None:
        return True
    if isinstance(val, str) and not val.strip():
        return True
    return False


def validate_dataset(base_dir: Path, batch_size: int = BATCH_SIZE) -> dict[str, Any]:
    raw_dir = base_dir / "raw"
    proc = psutil.Process(os.getpid())
    peak_rss_bytes = proc.memory_info().rss
    t0 = time.perf_counter()

    shard_stats: list[dict[str, Any]] = []
    schemas: list[dict[str, str]] = []
    total_metadata_rows = 0
    total_scanned_rows = 0

    missing_counts: Counter[str] = Counter()
    invalid_ages = 0
    numeric_values = 0
    non_numeric_values = 0
    malformed_numeric_values = 0
    valid_loinc_rows = 0
    invalid_loinc_rows = 0
    duplicate_rows = 0

    seen_row_hashes: set[int] = set()
    doc_reading_counts: Counter[int] = Counter()
    distinct_tests: set[str] = set()
    distinct_loincs: set[str] = set()
    distinct_units: set[str] = set()
    distinct_specimens: set[str] = set()

    for shard in SHARDS:
        path = raw_dir / shard["local_name"]
        pf = pq.ParquetFile(path)
        meta_rows = pf.metadata.num_rows
        total_metadata_rows += meta_rows
        schema_dict = {field.name: str(field.type) for field in pf.schema_arrow}
        schemas.append(schema_dict)

        missing_cols = [c for c in EXPECTED_COLUMNS if c not in schema_dict]
        if missing_cols:
            raise RuntimeError(f"Shard {shard['local_name']} missing expected columns: {missing_cols}")

        shard_scanned = 0
        for batch in pf.iter_batches(batch_size=batch_size):
            cols = batch.to_pydict()
            n = batch.num_rows
            shard_scanned += n
            total_scanned_rows += n

            doc_col = cols["document_id"]
            age_col = cols["age"]
            gen_col = cols["gender"]
            test_col = cols["test_name"]
            rng_col = cols["display_ranges"]
            val_col = cols["value"]
            unit_col = cols["unit"]
            spec_col = cols["specimen"]
            loinc_col = cols["loinc"]

            for i in range(n):
                d_id = doc_col[i]
                age = age_col[i]
                gen = gen_col[i]
                t_name = test_col[i]
                d_rng = rng_col[i]
                val = val_col[i]
                unit = unit_col[i]
                spec = spec_col[i]
                loinc = loinc_col[i]

                if _is_missing(d_id):
                    missing_counts["document_id"] += 1
                else:
                    doc_reading_counts[_hash64(str(d_id))] += 1

                if _is_missing(age):
                    missing_counts["age"] += 1
                else:
                    try:
                        age_num = float(age)
                        if age_num < 0 or age_num > 125:
                            invalid_ages += 1
                    except (TypeError, ValueError):
                        invalid_ages += 1

                if _is_missing(gen):
                    missing_counts["gender"] += 1

                if _is_missing(t_name):
                    missing_counts["test_name"] += 1
                else:
                    distinct_tests.add(str(t_name).strip())

                if _is_missing(d_rng):
                    missing_counts["display_ranges"] += 1

                if _is_missing(val):
                    missing_counts["value"] += 1
                else:
                    val_str = str(val).strip()
                    if _NUMERIC_RE.match(val_str):
                        numeric_values += 1
                    elif any(ch.isdigit() for ch in val_str) and ".." in val_str:
                        malformed_numeric_values += 1
                    else:
                        non_numeric_values += 1

                if _is_missing(unit):
                    missing_counts["unit"] += 1
                else:
                    distinct_units.add(str(unit).strip())

                if _is_missing(spec):
                    missing_counts["specimen"] += 1
                else:
                    distinct_specimens.add(str(spec).strip())

                if _is_missing(loinc):
                    missing_counts["loinc"] += 1
                else:
                    loinc_str = str(loinc).strip()
                    distinct_loincs.add(loinc_str)
                    if _LOINC_RE.match(loinc_str):
                        valid_loinc_rows += 1
                    else:
                        invalid_loinc_rows += 1

                row_sig = f"{d_id}|{age}|{gen}|{t_name}|{d_rng}|{val}|{unit}|{spec}|{loinc}"
                rh = _hash64(row_sig)
                if rh in seen_row_hashes:
                    duplicate_rows += 1
                else:
                    seen_row_hashes.add(rh)

            rss = proc.memory_info().rss
            if rss > peak_rss_bytes:
                peak_rss_bytes = rss

            if total_scanned_rows % 1_000_000 < batch_size:
                print(
                    f"  Scanned {total_scanned_rows:,} rows | "
                    f"RSS={rss / (1024 * 1024):.1f} MB"
                )

        shard_stats.append(
            {
                "shard": shard["local_name"],
                "metadata_rows": meta_rows,
                "scanned_rows": shard_scanned,
                "schema_match": meta_rows == shard_scanned,
            }
        )

    duration_s = round(time.perf_counter() - t0, 3)
    counts_list = list(doc_reading_counts.values())
    unusual_docs = sum(1 for c in counts_list if c <= 1 or c > 200)

    return {
        "batch_size": batch_size,
        "validation_duration_seconds": duration_s,
        "throughput_rows_per_second": round(total_scanned_rows / duration_s, 1) if duration_s > 0 else 0.0,
        "peak_rss_bytes": peak_rss_bytes,
        "peak_rss_mb": round(peak_rss_bytes / (1024 * 1024), 2),
        "schemas_compatible": schemas[0] == schemas[1] if len(schemas) == 2 else True,
        "schema": schemas[0] if schemas else {},
        "total_metadata_rows": total_metadata_rows,
        "total_scanned_rows": total_scanned_rows,
        "metadata_matches_scan": total_metadata_rows == total_scanned_rows,
        "shards": shard_stats,
        "missing_counts": dict(missing_counts),
        "quality_metrics": {
            "invalid_ages": invalid_ages,
            "numeric_values": numeric_values,
            "non_numeric_values": non_numeric_values,
            "malformed_numeric_values": malformed_numeric_values,
            "valid_loinc_rows": valid_loinc_rows,
            "invalid_loinc_rows": invalid_loinc_rows,
            "duplicate_rows": duplicate_rows,
        },
        "distinct_counts": {
            "distinct_document_ids": len(doc_reading_counts),
            "distinct_test_names": len(distinct_tests),
            "distinct_loinc_values": len(distinct_loincs),
            "distinct_units": len(distinct_units),
            "distinct_specimens": len(distinct_specimens),
        },
        "document_stats": {
            "distinct_documents": len(doc_reading_counts),
            "min_readings_per_document": min(counts_list) if counts_list else 0,
            "max_readings_per_document": max(counts_list) if counts_list else 0,
            "avg_readings_per_document": round(sum(counts_list) / len(counts_list), 2) if counts_list else 0.0,
            "unusual_documents_count_le1_or_gt200": unusual_docs,
        },
    }


def main() -> None:
    base_dir = Path(__file__).resolve().parent
    meta_dir = base_dir / "metadata"
    manifests_dir = base_dir / "manifests"
    meta_dir.mkdir(parents=True, exist_ok=True)
    manifests_dir.mkdir(parents=True, exist_ok=True)

    dl_manifest = download_shards(base_dir)
    (manifests_dir / "download_manifest.json").write_text(
        json.dumps(dl_manifest, indent=2), encoding="utf-8"
    )
    checksum_manifest = {
        "repository": REPO_ID,
        "commit_sha": PINNED_COMMIT_SHA,
        "files": {
            f["local_path"]: {"size_bytes": f["size_bytes"], "sha256": f["sha256"]}
            for f in dl_manifest["files"]
        },
    }
    (manifests_dir / "checksum_manifest.json").write_text(
        json.dumps(checksum_manifest, indent=2), encoding="utf-8"
    )

    val_summary = validate_dataset(base_dir, batch_size=BATCH_SIZE)
    (meta_dir / "validation_summary.json").write_text(
        json.dumps(val_summary, indent=2), encoding="utf-8"
    )
    (meta_dir / "schema.json").write_text(
        json.dumps(val_summary["schema"], indent=2), encoding="utf-8"
    )
    (meta_dir / "source_metadata.json").write_text(
        json.dumps(
            {
                "publisher": PUBLISHER,
                "dataset_name": "NidaanKosha-100k-V1.0",
                "repository_url": REPO_URL,
                "license": LICENSE_ID,
                "branch_ref": BRANCH_REF,
                "commit_sha": PINNED_COMMIT_SHA,
                "downloaded_at": dl_manifest["download_completed_at"],
                "attribution": "Eka Care — NidaanKosha-100k-V1.0 (CC BY-SA 4.0)",
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (meta_dir / "dataset_metadata.json").write_text(
        json.dumps(
            {
                "dataset_name": "NidaanKosha-100k-V1.0",
                "publisher": PUBLISHER,
                "license": LICENSE_ID,
                "commit_sha": PINNED_COMMIT_SHA,
                "total_rows": val_summary["total_scanned_rows"],
                "distinct_documents": val_summary["distinct_counts"]["distinct_document_ids"],
                "shards": len(SHARDS),
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print("INGESTION & VALIDATION COMPLETE:")
    print(json.dumps({
        "total_rows": val_summary["total_scanned_rows"],
        "distinct_documents": val_summary["distinct_counts"]["distinct_document_ids"],
        "peak_rss_mb": val_summary["peak_rss_mb"],
        "download_s": dl_manifest["download_duration_seconds"],
        "validation_s": val_summary["validation_duration_seconds"],
    }, indent=2))


if __name__ == "__main__":
    main()
