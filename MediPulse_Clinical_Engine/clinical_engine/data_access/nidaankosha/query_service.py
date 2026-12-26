"""High-level bounded analytical queries over NidaanKosha-100k-V1.0 using Polars Lazy API."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import polars as pl

from clinical_engine.data_access.nidaankosha.repository import NidaanKoshaRepository
from clinical_engine.data_access.nidaankosha.schema import NIDAANKOSHA_COLUMNS
from clinical_engine.data_access.nidaankosha.validation import (
    validate_limit_offset,
    validate_non_empty_string,
)


class NidaanKoshaQueryService:
    """Bounded analytical aggregations over NidaanKosha Parquet shards."""

    def __init__(self, repository: NidaanKoshaRepository) -> None:
        self._repo = repository
        self._reader = repository._reader

    def _frequency_top_n(
        self,
        column: str,
        *,
        top_n: int = 50,
        filter_expr: Optional[pl.Expr] = None,
        extra_columns: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        lim, _ = validate_limit_offset(top_n, 0, max_limit=1000)
        cols = [column] + ([c for c in (extra_columns or []) if c != column])
        lf = self._reader.scan_lazy(columns=cols)
        if filter_expr is not None:
            lf = lf.filter(filter_expr)
        lf = (
            lf.filter(pl.col(column).is_not_null())
            .group_by(column)
            .agg(pl.len().alias("count"))
            .sort("count", descending=True)
            .slice(0, lim)
        )
        return self._reader.collect_aggregation(lf).to_dicts()

    def biomarker_coverage_analysis(self, *, top_n: int = 50) -> Dict[str, Any]:
        top_tests = self.test_name_frequency_analysis(top_n=top_n)
        top_loincs = self.loinc_frequency_analysis(top_n=top_n)
        total = self._repo.get_total_readings()
        return {
            "total_readings": total,
            "top_test_names": top_tests,
            "top_loinc_codes": top_loincs,
        }

    def loinc_frequency_analysis(self, *, top_n: int = 50) -> List[Dict[str, Any]]:
        return self._frequency_top_n("loinc", top_n=top_n)

    def test_name_frequency_analysis(self, *, top_n: int = 50) -> List[Dict[str, Any]]:
        return self._frequency_top_n("test_name", top_n=top_n)

    def unit_distribution_analysis(
        self,
        *,
        test_name: Optional[str] = None,
        loinc: Optional[str] = None,
        top_n: int = 50,
    ) -> List[Dict[str, Any]]:
        expr: Optional[pl.Expr] = None
        extra: List[str] = []
        if test_name is not None:
            q = validate_non_empty_string(test_name, "test_name")
            expr = pl.col("test_name") == q
            extra.append("test_name")
        if loinc is not None:
            q_loinc = validate_non_empty_string(loinc, "loinc")
            loinc_expr = pl.col("loinc") == q_loinc
            expr = loinc_expr if expr is None else (expr & loinc_expr)
            extra.append("loinc")
        return self._frequency_top_n("unit", top_n=top_n, filter_expr=expr, extra_columns=extra)

    def specimen_distribution_analysis(self, *, top_n: int = 50) -> List[Dict[str, Any]]:
        return self._frequency_top_n("specimen", top_n=top_n)

    def age_distribution_analysis(self) -> Dict[str, Any]:
        lf = self._reader.scan_lazy(columns=["age"]).select(
            pl.col("age").min().alias("min_age"),
            pl.col("age").max().alias("max_age"),
            pl.col("age").mean().round(2).alias("mean_age"),
            pl.col("age").median().alias("median_age"),
            pl.col("age").null_count().alias("null_count"),
        )
        return self._reader.collect_aggregation(lf).to_dicts()[0]

    def gender_distribution_analysis(self) -> List[Dict[str, Any]]:
        return self._frequency_top_n("gender", top_n=20)

    def missing_value_analysis(self) -> Dict[str, int]:
        lf = self._reader.scan_lazy(columns=list(NIDAANKOSHA_COLUMNS)).select(
            [pl.col(c).null_count().alias(c) for c in NIDAANKOSHA_COLUMNS]
        )
        row = self._reader.collect_aggregation(lf).to_dicts()[0]
        return {k: int(v) for k, v in row.items()}

    def document_level_statistics(self) -> Dict[str, Any]:
        lf = (
            self._reader.scan_lazy(columns=["document_id"])
            .group_by("document_id")
            .agg(pl.len().alias("readings"))
            .select(
                pl.len().alias("distinct_documents"),
                pl.col("readings").min().alias("min_readings_per_document"),
                pl.col("readings").max().alias("max_readings_per_document"),
                pl.col("readings").mean().round(2).alias("avg_readings_per_document"),
            )
        )
        return self._reader.collect_aggregation(lf).to_dicts()[0]

    def dataset_quality_summary(self) -> Dict[str, Any]:
        total = self._repo.get_total_readings()
        missing = self.missing_value_analysis()
        doc_stats = self.document_level_statistics()
        return {
            "total_readings": total,
            "missing_counts": missing,
            "document_statistics": doc_stats,
        }
