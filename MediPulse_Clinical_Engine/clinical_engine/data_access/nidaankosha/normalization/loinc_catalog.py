"""Polars LazyFrame builder for NidaanKosha LOINC catalog."""

from __future__ import annotations

import polars as pl

from clinical_engine.data_access.nidaankosha.normalization.mapping_scorer import is_valid_loinc_format
from clinical_engine.data_access.nidaankosha.reader import NidaanKoshaParquetReader


def build_loinc_catalog(reader: NidaanKoshaParquetReader) -> pl.DataFrame:
    """Aggregate all distinct LOINC values across 6.84M rows using streaming Polars."""
    lf = (
        reader.scan_lazy(columns=["loinc", "document_id", "test_name", "unit", "specimen", "value"])
        .filter(pl.col("loinc").is_not_null())
        .group_by("loinc")
        .agg(
            pl.len().alias("observation_count"),
            pl.col("document_id").n_unique().alias("distinct_document_count"),
            pl.col("test_name").drop_nulls().n_unique().alias("distinct_test_name_count"),
            pl.col("unit").drop_nulls().n_unique().alias("distinct_unit_count"),
            pl.col("specimen").drop_nulls().n_unique().alias("distinct_specimen_count"),
            pl.col("unit").null_count().alias("missing_unit_count"),
            pl.col("test_name").drop_nulls().unique().head(5).alias("sample_test_names"),
            pl.col("unit").drop_nulls().unique().head(5).alias("sample_units"),
            pl.col("specimen").drop_nulls().unique().head(5).alias("sample_specimens"),
        )
        .sort("observation_count", descending=True)
    )
    df = reader.collect_aggregation(lf)
    valid_flags = [is_valid_loinc_format(v) for v in df["loinc"].to_list()]
    return df.with_columns(pl.Series("valid_loinc_format", valid_flags))
