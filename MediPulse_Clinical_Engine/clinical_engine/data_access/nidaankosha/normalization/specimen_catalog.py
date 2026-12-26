"""Polars LazyFrame builder for NidaanKosha specimen vocabulary."""

from __future__ import annotations

import polars as pl

from clinical_engine.data_access.nidaankosha.normalization.text_normalizer import normalize_specimen
from clinical_engine.data_access.nidaankosha.reader import NidaanKoshaParquetReader


def build_specimen_catalog(reader: NidaanKoshaParquetReader) -> pl.DataFrame:
    """Aggregate all distinct specimen strings with normalized search keys."""
    lf = (
        reader.scan_lazy(columns=["specimen", "document_id", "test_name", "loinc"])
        .filter(pl.col("specimen").is_not_null())
        .group_by("specimen")
        .agg(
            pl.len().alias("observation_count"),
            pl.col("document_id").n_unique().alias("distinct_document_count"),
            pl.col("test_name").drop_nulls().n_unique().alias("distinct_test_name_count"),
            pl.col("loinc").drop_nulls().n_unique().alias("distinct_loinc_count"),
        )
        .sort("observation_count", descending=True)
    )
    df = reader.collect_aggregation(lf)
    norm_specs = [normalize_specimen(s) for s in df["specimen"].to_list()]
    return df.with_columns(pl.Series("normalized_specimen", norm_specs))
