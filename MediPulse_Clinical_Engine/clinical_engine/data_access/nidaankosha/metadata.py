"""Metadata and manifest loader preserving Eka Care attribution and CC BY-SA 4.0 license."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any, Dict, List

from clinical_engine.data_access.nidaankosha.exceptions import NidaanKoshaStorageError


@dataclass(frozen=True)
class NidaanKoshaMetadata:
    """Immutable metadata and provenance for the downloaded NidaanKosha snapshot."""

    dataset_name: str
    publisher: str
    license: str
    repository_url: str
    branch_ref: str
    commit_sha: str
    downloaded_at: str
    shards: List[str]
    checksums: Dict[str, Dict[str, Any]]
    verified_row_count: int
    distinct_document_count: int
    attribution: str


def load_nidaankosha_metadata(dataset_dir: Path) -> NidaanKoshaMetadata:
    """Load source, dataset, download, and checksum metadata from disk."""
    try:
        source_meta = json.loads(
            (dataset_dir / "metadata" / "source_metadata.json").read_text(encoding="utf-8")
        )
        dataset_meta = json.loads(
            (dataset_dir / "metadata" / "dataset_metadata.json").read_text(encoding="utf-8")
        )
        download_meta = json.loads(
            (dataset_dir / "manifests" / "download_manifest.json").read_text(encoding="utf-8")
        )
        checksum_meta = json.loads(
            (dataset_dir / "manifests" / "checksum_manifest.json").read_text(encoding="utf-8")
        )
    except OSError as exc:
        raise NidaanKoshaStorageError(
            f"Missing NidaanKosha metadata or manifest file: {exc}"
        ) from exc
    except ValueError as exc:
        raise NidaanKoshaStorageError(
            f"Corrupt NidaanKosha metadata JSON: {exc}"
        ) from exc

    return NidaanKoshaMetadata(
        dataset_name=str(source_meta["dataset_name"]),
        publisher=str(source_meta["publisher"]),
        license=str(source_meta["license"]),
        repository_url=str(source_meta["repository_url"]),
        branch_ref=str(source_meta["branch_ref"]),
        commit_sha=str(source_meta["commit_sha"]),
        downloaded_at=str(download_meta["download_completed_at"]),
        shards=[str(f["local_path"]) for f in download_meta.get("files", [])],
        checksums=dict(checksum_meta.get("files", {})),
        verified_row_count=int(dataset_meta["total_rows"]),
        distinct_document_count=int(dataset_meta["distinct_documents"]),
        attribution=str(source_meta["attribution"]),
    )
