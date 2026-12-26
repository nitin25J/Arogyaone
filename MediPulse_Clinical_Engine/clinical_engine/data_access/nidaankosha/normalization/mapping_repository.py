"""Persistent Parquet catalog repository for NidaanKosha normalization mappings."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Dict, List

import polars as pl

from clinical_engine.data_access.nidaankosha.metadata import load_nidaankosha_metadata
from clinical_engine.data_access.nidaankosha.normalization.loinc_catalog import build_loinc_catalog
from clinical_engine.data_access.nidaankosha.normalization.name_catalog import (
    build_test_name_to_loinc_catalog,
    build_unique_test_name_catalog,
)
from clinical_engine.data_access.nidaankosha.normalization.specimen_catalog import build_specimen_catalog
from clinical_engine.data_access.nidaankosha.normalization.text_normalizer import normalize_test_name
from clinical_engine.data_access.nidaankosha.normalization.unit_catalog import build_unit_catalog
from clinical_engine.data_access.nidaankosha.reader import NidaanKoshaParquetReader


TRANSFORMATION_VERSION = "1.0.0"


class NidaanKoshaMappingRepository:
    """Reads and builds NidaanKosha Parquet normalization catalogs without modifying raw shards."""

    def __init__(
        self,
        dataset_dir: Path | str | None = None,
        *,
        catalog_subdir: str = "processed/normalization",
    ) -> None:
        self._reader = NidaanKoshaParquetReader(dataset_dir=dataset_dir)
        self.dataset_dir = self._reader.dataset_dir
        self.catalog_dir = self.dataset_dir / catalog_subdir

    @property
    def mappings_path(self) -> Path:
        return self.catalog_dir / "test_name_to_loinc_mappings.parquet"

    @property
    def test_names_path(self) -> Path:
        return self.catalog_dir / "unique_test_names.parquet"

    @property
    def loinc_path(self) -> Path:
        return self.catalog_dir / "unique_loinc_codes.parquet"

    @property
    def units_path(self) -> Path:
        return self.catalog_dir / "unit_vocabulary.parquet"

    @property
    def specimens_path(self) -> Path:
        return self.catalog_dir / "specimen_vocabulary.parquet"

    @property
    def manifest_path(self) -> Path:
        return self.catalog_dir / "catalog_manifest.json"

    def catalogs_exist(self) -> bool:
        return all(
            p.is_file()
            for p in (
                self.mappings_path,
                self.test_names_path,
                self.loinc_path,
                self.units_path,
                self.specimens_path,
                self.manifest_path,
            )
        )

    def build_all_catalogs(self) -> Dict[str, Any]:
        """Build all Phase 4 Parquet analytical catalogs from raw shards via Polars streaming."""
        self.catalog_dir.mkdir(parents=True, exist_ok=True)

        names_df = build_unique_test_name_catalog(self._reader)
        names_df.write_parquet(self.test_names_path)

        loinc_df = build_loinc_catalog(self._reader)
        loinc_df.write_parquet(self.loinc_path)

        mappings_df = build_test_name_to_loinc_catalog(self._reader)
        mappings_df.write_parquet(self.mappings_path)

        units_df = build_unit_catalog(self._reader)
        units_df.write_parquet(self.units_path)

        specimens_df = build_specimen_catalog(self._reader)
        specimens_df.write_parquet(self.specimens_path)

        try:
            meta = load_nidaankosha_metadata(self.dataset_dir)
            source_info = {
                "dataset_name": meta.dataset_name,
                "publisher": meta.publisher,
                "license": meta.license,
                "commit_sha": meta.commit_sha,
                "checksums": meta.checksums,
                "attribution": meta.attribution,
            }
        except Exception:
            source_info = {"dataset_name": "synthetic_or_custom", "license": "CC BY-SA 4.0"}

        manifest = {
            "transformation_version": TRANSFORMATION_VERSION,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "source": source_info,
            "row_counts": {
                "unique_test_names": names_df.height,
                "unique_loinc_codes": loinc_df.height,
                "test_name_to_loinc_mappings": mappings_df.height,
                "unit_vocabulary": units_df.height,
                "specimen_vocabulary": specimens_df.height,
            },
        }
        self.manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        return manifest

    def lookup_candidates_by_test_name(self, raw_test_name: str) -> List[Dict[str, Any]]:
        norm = normalize_test_name(raw_test_name)
        if not norm:
            return []
        df = (
            pl.scan_parquet(str(self.mappings_path))
            .filter(pl.col("normalized_test_name") == norm)
            .sort(["distinct_document_count", "observation_count"], descending=True)
            .collect(engine="streaming")
        )
        return df.to_dicts()

    def lookup_loinc_info(self, loinc: str) -> Dict[str, Any] | None:
        cleaned = loinc.strip()
        if not cleaned:
            return None
        df = (
            pl.scan_parquet(str(self.loinc_path))
            .filter(pl.col("loinc") == cleaned)
            .collect(engine="streaming")
        )
        rows = df.to_dicts()
        return rows[0] if rows else None

    def get_mappings_by_status(self, status: str, *, limit: int = 100) -> List[Dict[str, Any]]:
        df = (
            pl.scan_parquet(str(self.mappings_path))
            .filter(pl.col("mapping_status") == status)
            .sort("observation_count", descending=True)
            .slice(0, limit)
            .collect(engine="streaming")
        )
        return df.to_dicts()

    def get_invalid_loincs(self, *, limit: int = 100) -> List[Dict[str, Any]]:
        df = (
            pl.scan_parquet(str(self.loinc_path))
            .filter(pl.col("valid_loinc_format") == False)  # noqa: E712
            .sort("observation_count", descending=True)
            .slice(0, limit)
            .collect(engine="streaming")
        )
        return df.to_dicts()
