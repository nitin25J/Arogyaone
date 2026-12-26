"""Polars LazyFrame builder for NidaanKosha unique test-name and LOINC mapping catalogs."""

from __future__ import annotations

import polars as pl

from clinical_engine.data_access.nidaankosha.normalization.mapping_scorer import score_mapping_candidate
from clinical_engine.data_access.nidaankosha.normalization.text_normalizer import normalize_test_name
from clinical_engine.data_access.nidaankosha.reader import NidaanKoshaParquetReader


def _norm_expr(col_name: str = "test_name") -> pl.Expr:
    return (
        pl.col(col_name)
        .str.strip_chars()
        .str.to_lowercase()
        .str.replace_all(r"[,;:/\\|_(){}\[\]]+", " ")
        .str.replace_all(r"\s*[-–—]+\s*", " ")
        .str.replace_all(r"\s+", " ")
        .str.strip_chars()
    )


def build_unique_test_name_catalog(reader: NidaanKoshaParquetReader) -> pl.DataFrame:
    """Aggregate all distinct test_name strings across 6.84M rows using streaming Polars."""
    lf = (
        reader.scan_lazy(columns=["test_name", "document_id", "loinc", "unit", "specimen"])
        .filter(pl.col("test_name").is_not_null())
        .with_columns(_norm_expr("test_name").alias("normalized_test_name"))
        .group_by(["test_name", "normalized_test_name"])
        .agg(
            pl.len().alias("observation_count"),
            pl.col("document_id").n_unique().alias("distinct_document_count"),
            pl.col("loinc").drop_nulls().n_unique().alias("distinct_loinc_count"),
            pl.col("unit").drop_nulls().n_unique().alias("distinct_unit_count"),
            pl.col("specimen").drop_nulls().n_unique().alias("distinct_specimen_count"),
        )
        .sort("observation_count", descending=True)
    )
    return reader.collect_aggregation(lf)


def build_test_name_to_loinc_catalog(reader: NidaanKoshaParquetReader) -> pl.DataFrame:
    """Build normalized_test_name -> candidate LOINC mapping catalog with document-level evidence."""
    base_lf = (
        reader.scan_lazy(columns=["test_name", "document_id", "loinc", "unit", "specimen"])
        .filter(pl.col("test_name").is_not_null())
        .with_columns(
            _norm_expr("test_name").alias("normalized_test_name"),
            pl.col("loinc").fill_null("").str.strip_chars().alias("candidate_loinc"),
        )
    )

    # Total documents and distinct LOINCs per normalized_test_name
    name_totals_df = reader.collect_aggregation(
        base_lf.group_by("normalized_test_name").agg(
            pl.col("document_id").n_unique().alias("total_documents_for_name"),
            pl.col("loinc").drop_nulls().n_unique().alias("distinct_loinc_count_for_name"),
        )
    )

    # Pair statistics per (normalized_test_name, candidate_loinc)
    pair_df = reader.collect_aggregation(
        base_lf.group_by(["normalized_test_name", "candidate_loinc"]).agg(
            pl.len().alias("observation_count"),
            pl.col("document_id").n_unique().alias("distinct_document_count"),
            pl.col("test_name").first().alias("representative_original_name"),
            pl.col("loinc").null_count().alias("missing_loinc_rows"),
            pl.col("unit").drop_nulls().mode().first().alias("top_unit"),
            pl.col("specimen").drop_nulls().mode().first().alias("top_specimen"),
            pl.col("unit").drop_nulls().unique().head(5).alias("sample_units"),
            pl.col("specimen").drop_nulls().unique().head(5).alias("sample_specimens"),
        )
    )

    # Top unit & specimen counts per pair for consistency ratios
    top_unit_df = reader.collect_aggregation(
        base_lf.filter(pl.col("unit").is_not_null())
        .group_by(["normalized_test_name", "candidate_loinc", "unit"])
        .agg(pl.len().alias("u_cnt"))
        .sort("u_cnt", descending=True)
        .group_by(["normalized_test_name", "candidate_loinc"])
        .agg(pl.col("u_cnt").first().alias("top_unit_count"))
    )
    top_spec_df = reader.collect_aggregation(
        base_lf.filter(pl.col("specimen").is_not_null())
        .group_by(["normalized_test_name", "candidate_loinc", "specimen"])
        .agg(pl.len().alias("s_cnt"))
        .sort("s_cnt", descending=True)
        .group_by(["normalized_test_name", "candidate_loinc"])
        .agg(pl.col("s_cnt").first().alias("top_specimen_count"))
    )

    merged = (
        pair_df.join(name_totals_df, on="normalized_test_name", how="left")
        .join(top_unit_df, on=["normalized_test_name", "candidate_loinc"], how="left")
        .join(top_spec_df, on=["normalized_test_name", "candidate_loinc"], how="left")
        .with_columns(
            pl.col("top_unit_count").fill_null(0),
            pl.col("top_specimen_count").fill_null(0),
        )
    )

    statuses = []
    confidences = []
    doc_shares = []
    unit_ratios = []
    spec_ratios = []
    valid_fmts = []
    rationales = []

    for row in merged.iter_rows(named=True):
        cand = row["candidate_loinc"] or None
        status, ev = score_mapping_candidate(
            candidate_loinc=cand,
            observation_count=int(row["observation_count"]),
            distinct_document_count=int(row["distinct_document_count"]),
            total_documents_for_name=int(row["total_documents_for_name"]),
            distinct_loinc_count_for_name=int(row["distinct_loinc_count_for_name"]),
            top_unit_count=int(row["top_unit_count"]),
            top_specimen_count=int(row["top_specimen_count"]),
        )
        statuses.append(status.value)
        confidences.append(ev.confidence_score)
        doc_shares.append(ev.proportion_of_documents)
        unit_ratios.append(ev.unit_consistency_ratio)
        spec_ratios.append(ev.specimen_consistency_ratio)
        valid_fmts.append(ev.valid_loinc_format)
        rationales.append(ev.rationale)

    return merged.with_columns(
        pl.Series("mapping_status", statuses),
        pl.Series("confidence_score", confidences),
        pl.Series("proportion_of_documents", doc_shares),
        pl.Series("unit_consistency_ratio", unit_ratios),
        pl.Series("specimen_consistency_ratio", spec_ratios),
        pl.Series("valid_loinc_format", valid_fmts),
        pl.Series("external_terminology_verified", [False] * len(statuses)),
        pl.Series("rationale", rationales),
    ).sort(["observation_count", "distinct_document_count"], descending=True)
