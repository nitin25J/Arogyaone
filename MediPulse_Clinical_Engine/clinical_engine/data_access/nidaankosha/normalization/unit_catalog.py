"""Polars LazyFrame builder for NidaanKosha unit vocabulary enriched with UnitLexicalNormalizer."""

from __future__ import annotations

import polars as pl

from clinical_engine.data_access.nidaankosha.reader import NidaanKoshaParquetReader
from clinical_engine.pipeline.normalizer import UnitLexicalNormalizer


def build_unit_catalog(reader: NidaanKoshaParquetReader) -> pl.DataFrame:
    """Aggregate all distinct units and classify via MediPulse UnitLexicalNormalizer."""
    lf = (
        reader.scan_lazy(columns=["unit", "document_id", "loinc", "test_name"])
        .filter(pl.col("unit").is_not_null())
        .group_by("unit")
        .agg(
            pl.len().alias("observation_count"),
            pl.col("document_id").n_unique().alias("distinct_document_count"),
            pl.col("loinc").drop_nulls().n_unique().alias("distinct_loinc_count"),
            pl.col("test_name").drop_nulls().n_unique().alias("distinct_test_name_count"),
        )
        .sort("observation_count", descending=True)
    )
    df = reader.collect_aggregation(lf)

    lex_units: list[str | None] = []
    lex_statuses: list[str] = []
    for raw_u in df["unit"].to_list():
        norm_u, err = UnitLexicalNormalizer.normalize_unit(raw_u)
        lex_units.append(norm_u)
        lex_statuses.append("LEXICAL_NORMALIZED" if err is None and norm_u is not None else "UNRECOGNIZED_UNIT")

    return df.with_columns(
        pl.Series("lexical_normalized_unit", lex_units),
        pl.Series("lexical_status", lex_statuses),
    )
