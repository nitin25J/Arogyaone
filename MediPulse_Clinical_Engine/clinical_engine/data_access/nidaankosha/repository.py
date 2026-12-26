"""Read-only NidaanKosha repository backed by Polars LazyFrames and Parquet."""

from __future__ import annotations

import os
from pathlib import Path
import time
from typing import Any, Dict, List, Optional, Sequence

import polars as pl
import psutil

from clinical_engine.data_access.nidaankosha.exceptions import NidaanKoshaValidationError
from clinical_engine.data_access.nidaankosha.metadata import (
    NidaanKoshaMetadata,
    load_nidaankosha_metadata,
)
from clinical_engine.data_access.nidaankosha.reader import NidaanKoshaParquetReader
from clinical_engine.data_access.nidaankosha.validation import (
    validate_limit_offset,
    validate_non_empty_string,
)


class NidaanKoshaRepository:
    """Read-only repository for querying NidaanKosha-100k-V1.0 laboratory observations."""

    def __init__(
        self,
        dataset_dir: Path | str | None = None,
        *,
        expected_shards: Sequence[str] = ("0000.parquet", "0001.parquet"),
    ) -> None:
        self._reader = NidaanKoshaParquetReader(
            dataset_dir=dataset_dir,
            expected_shards=expected_shards,
        )
        self._proc = psutil.Process(os.getpid())
        self.last_query_telemetry: Dict[str, Any] = {}

    def _record_telemetry(self, op: str, t0: float, rows_returned: int) -> None:
        self.last_query_telemetry = {
            "operation": op,
            "duration_seconds": round(time.perf_counter() - t0, 4),
            "rows_returned": rows_returned,
            "rss_mb": round(self._proc.memory_info().rss / (1024 * 1024), 2),
        }

    def get_dataset_metadata(self) -> NidaanKoshaMetadata:
        return load_nidaankosha_metadata(self._reader.dataset_dir)

    def get_total_readings(self) -> int:
        t0 = time.perf_counter()
        total = self._reader.get_metadata_row_count()
        self._record_telemetry("get_total_readings", t0, 1)
        return total

    def get_distinct_document_count(self) -> int:
        t0 = time.perf_counter()
        lf = self._reader.scan_lazy(columns=["document_id"]).select(
            pl.col("document_id").drop_nulls().n_unique().alias("distinct_docs")
        )
        df = self._reader.collect_aggregation(lf)
        count = int(df["distinct_docs"][0])
        self._record_telemetry("get_distinct_document_count", t0, 1)
        return count

    def query_observations(
        self,
        *,
        loinc: Optional[str] = None,
        test_name: Optional[str] = None,
        exact_test_name: bool = True,
        unit: Optional[str] = None,
        specimen: Optional[str] = None,
        min_age: Optional[int] = None,
        max_age: Optional[int] = None,
        gender: Optional[str] = None,
        document_id: Optional[str] = None,
        columns: Optional[Sequence[str]] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """Execute a validated multi-filter query with column projection and pagination."""
        t0 = time.perf_counter()
        lf = self._reader.scan_lazy(columns=columns)

        if loinc is not None:
            q_loinc = validate_non_empty_string(loinc, "loinc")
            lf = lf.filter(pl.col("loinc") == q_loinc)

        if test_name is not None:
            q_test = validate_non_empty_string(test_name, "test_name")
            if exact_test_name:
                lf = lf.filter(pl.col("test_name") == q_test)
            else:
                lf = lf.filter(
                    pl.col("test_name").str.to_lowercase().str.contains(q_test.lower(), literal=True)
                )

        if unit is not None:
            q_unit = validate_non_empty_string(unit, "unit")
            lf = lf.filter(pl.col("unit") == q_unit)

        if specimen is not None:
            q_spec = validate_non_empty_string(specimen, "specimen")
            lf = lf.filter(pl.col("specimen") == q_spec)

        if min_age is not None:
            if not isinstance(min_age, int) or min_age < 0 or min_age > 125:
                raise NidaanKoshaValidationError(f"Invalid min_age: {min_age!r}")
            lf = lf.filter(pl.col("age") >= min_age)

        if max_age is not None:
            if not isinstance(max_age, int) or max_age < 0 or max_age > 125:
                raise NidaanKoshaValidationError(f"Invalid max_age: {max_age!r}")
            lf = lf.filter(pl.col("age") <= max_age)

        if min_age is not None and max_age is not None and min_age > max_age:
            raise NidaanKoshaValidationError("min_age cannot exceed max_age.")

        if gender is not None:
            q_gender = validate_non_empty_string(gender, "gender")
            lf = lf.filter(pl.col("gender").str.to_lowercase() == q_gender.lower())

        if document_id is not None:
            q_doc = validate_non_empty_string(document_id, "document_id")
            lf = lf.filter(pl.col("document_id") == q_doc)

        df = self._reader.collect_bounded(lf, limit=limit, offset=offset)
        rows = df.to_dicts()
        self._record_telemetry("query_observations", t0, len(rows))
        return rows

    def search_by_loinc(
        self, loinc: str, *, limit: int = 100, offset: int = 0
    ) -> List[Dict[str, Any]]:
        return self.query_observations(
            loinc=loinc,
            columns=["test_name", "loinc", "value", "unit", "specimen", "document_id", "age", "gender"],
            limit=limit,
            offset=offset,
        )

    def search_by_test_name(
        self, test_name: str, *, exact: bool = True, limit: int = 100, offset: int = 0
    ) -> List[Dict[str, Any]]:
        return self.query_observations(
            test_name=test_name,
            exact_test_name=exact,
            limit=limit,
            offset=offset,
        )

    def search_by_unit(
        self, unit: str, *, limit: int = 100, offset: int = 0
    ) -> List[Dict[str, Any]]:
        return self.query_observations(unit=unit, limit=limit, offset=offset)

    def search_by_specimen(
        self, specimen: str, *, limit: int = 100, offset: int = 0
    ) -> List[Dict[str, Any]]:
        return self.query_observations(specimen=specimen, limit=limit, offset=offset)

    def filter_by_age(
        self,
        min_age: Optional[int] = None,
        max_age: Optional[int] = None,
        *,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        if min_age is None and max_age is None:
            raise NidaanKoshaValidationError("At least one of min_age or max_age must be provided.")
        return self.query_observations(min_age=min_age, max_age=max_age, limit=limit, offset=offset)

    def filter_by_gender(
        self, gender: str, *, limit: int = 100, offset: int = 0
    ) -> List[Dict[str, Any]]:
        return self.query_observations(gender=gender, limit=limit, offset=offset)

    def get_document_observations(
        self, document_id: str, *, limit: int = 500, offset: int = 0
    ) -> List[Dict[str, Any]]:
        return self.query_observations(document_id=document_id, limit=limit, offset=offset)

    def get_readings_by_document_id(
        self, document_id: str, *, limit: int = 500, offset: int = 0
    ) -> List[Dict[str, Any]]:
        return self.get_document_observations(document_id, limit=limit, offset=offset)

    def _get_distinct_column_values(
        self, column: str, *, limit: int = 1000, offset: int = 0
    ) -> List[str]:
        t0 = time.perf_counter()
        lim, off = validate_limit_offset(limit, offset)
        lf = (
            self._reader.scan_lazy(columns=[column])
            .filter(pl.col(column).is_not_null())
            .unique()
            .sort(column)
            .slice(off, lim)
        )
        df = self._reader.collect_aggregation(lf)
        vals = [str(v) for v in df[column].to_list()]
        self._record_telemetry(f"distinct_{column}", t0, len(vals))
        return vals

    def get_distinct_loinc_values(self, *, limit: int = 1000, offset: int = 0) -> List[str]:
        return self._get_distinct_column_values("loinc", limit=limit, offset=offset)

    def get_distinct_test_names(self, *, limit: int = 1000, offset: int = 0) -> List[str]:
        return self._get_distinct_column_values("test_name", limit=limit, offset=offset)

    def get_distinct_units(self, *, limit: int = 1000, offset: int = 0) -> List[str]:
        return self._get_distinct_column_values("unit", limit=limit, offset=offset)

    def get_distinct_specimens(self, *, limit: int = 100, offset: int = 0) -> List[str]:
        return self._get_distinct_column_values("specimen", limit=limit, offset=offset)
