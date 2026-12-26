"""Summary audit statistics over NidaanKosha normalization Parquet catalogs."""

from __future__ import annotations

from typing import Any, Dict

import polars as pl

from clinical_engine.data_access.nidaankosha.normalization.mapping_repository import (
    NidaanKoshaMappingRepository,
)


def generate_normalization_audit(repo: NidaanKoshaMappingRepository) -> Dict[str, Any]:
    """Compute exact counts across all normalization catalogs using Polars Lazy API."""
    status_counts_df = (
        pl.scan_parquet(str(repo.mappings_path))
        .group_by("mapping_status")
        .agg(
            pl.len().alias("mapping_rows"),
            pl.col("observation_count").sum().alias("total_observations"),
        )
        .sort("total_observations", descending=True)
        .collect(engine="streaming")
    )

    unit_lex_df = (
        pl.scan_parquet(str(repo.units_path))
        .group_by("lexical_status")
        .agg(
            pl.len().alias("distinct_units"),
            pl.col("observation_count").sum().alias("total_observations"),
        )
        .collect(engine="streaming")
    )

    invalid_loinc_df = (
        pl.scan_parquet(str(repo.loinc_path))
        .group_by("valid_loinc_format")
        .agg(
            pl.len().alias("distinct_loincs"),
            pl.col("observation_count").sum().alias("total_observations"),
        )
        .collect(engine="streaming")
    )

    spec_df = (
        pl.scan_parquet(str(repo.specimens_path))
        .select(["specimen", "normalized_specimen", "observation_count", "distinct_document_count"])
        .collect(engine="streaming")
    )

    return {
        "mapping_status_breakdown": status_counts_df.to_dicts(),
        "unit_lexical_breakdown": unit_lex_df.to_dicts(),
        "loinc_validity_breakdown": invalid_loinc_df.to_dicts(),
        "specimen_catalog": spec_df.to_dicts(),
    }
