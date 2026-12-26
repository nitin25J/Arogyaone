"""Safe Polars LazyFrame reader for immutable NidaanKosha Parquet shards."""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional, Sequence

import polars as pl
import pyarrow.parquet as pq

from clinical_engine.data_access.nidaankosha.exceptions import (
    NidaanKoshaQueryError,
    NidaanKoshaStorageError,
)
from clinical_engine.data_access.nidaankosha.schema import validate_parquet_schema
from clinical_engine.data_access.nidaankosha.validation import (
    MAX_QUERY_LIMIT,
    validate_columns,
    validate_limit_offset,
)


DEFAULT_DATASET_DIR = (
    Path(__file__).resolve().parents[3] / "datasets" / "nidaankosha"
)
DEFAULT_SHARDS: tuple[str, ...] = ("0000.parquet", "0001.parquet")


class NidaanKoshaParquetReader:
    """Read-only Polars LazyFrame reader over immutable NidaanKosha Parquet shards."""

    def __init__(
        self,
        dataset_dir: Path | str | None = None,
        *,
        expected_shards: Sequence[str] = DEFAULT_SHARDS,
    ) -> None:
        self.dataset_dir = Path(dataset_dir).resolve() if dataset_dir else DEFAULT_DATASET_DIR.resolve()
        self.raw_dir = self.dataset_dir / "raw"
        self.expected_shards = tuple(expected_shards)
        self.shard_paths: List[Path] = []
        self.schemas: List[dict[str, str]] = []
        self._discover_and_validate()

    def _discover_and_validate(self) -> None:
        if not self.raw_dir.is_dir():
            raise NidaanKoshaStorageError(
                f"NidaanKosha raw Parquet directory not found: {self.raw_dir}"
            )
        discovered: List[Path] = []
        schemas: List[dict[str, str]] = []
        for shard_name in self.expected_shards:
            shard_path = self.raw_dir / shard_name
            if not shard_path.is_file():
                raise NidaanKoshaStorageError(
                    f"Required NidaanKosha Parquet shard missing: {shard_path}"
                )
            schema_map = validate_parquet_schema(shard_path)
            discovered.append(shard_path)
            schemas.append(schema_map)

        if len(schemas) > 1 and any(s != schemas[0] for s in schemas[1:]):
            raise NidaanKoshaStorageError("Parquet shard schemas do not match across shards.")

        self.shard_paths = discovered
        self.schemas = schemas

    def get_metadata_row_count(self) -> int:
        """Read total row count directly from Parquet footer metadata without loading data."""
        total = 0
        for p in self.shard_paths:
            total += pq.ParquetFile(p).metadata.num_rows
        return total

    def scan_lazy(self, columns: Sequence[str] | None = None) -> pl.LazyFrame:
        """Return a Polars LazyFrame over all shards with optional column projection."""
        validated_cols = validate_columns(columns)
        lf = pl.scan_parquet([str(p) for p in self.shard_paths])
        if validated_cols is not None:
            lf = lf.select(validated_cols)
        return lf

    def collect_bounded(
        self,
        lf: pl.LazyFrame,
        *,
        limit: int = 100,
        offset: int = 0,
        max_limit: int = MAX_QUERY_LIMIT,
        streaming: bool = True,
    ) -> pl.DataFrame:
        """Execute a LazyFrame with strict pagination bounds and streaming execution."""
        lim, off = validate_limit_offset(limit, offset, max_limit=max_limit)
        bounded = lf.slice(off, lim)
        try:
            if streaming:
                return bounded.collect(engine="streaming")
            return bounded.collect()
        except Exception as exc:
            raise NidaanKoshaQueryError(f"Polars query execution failed: {exc}") from exc

    def collect_aggregation(
        self,
        lf: pl.LazyFrame,
        *,
        streaming: bool = True,
    ) -> pl.DataFrame:
        """Execute a bounded aggregation LazyFrame (e.g., scalar count or top-N group_by)."""
        try:
            if streaming:
                return lf.collect(engine="streaming")
            return lf.collect()
        except Exception as exc:
            raise NidaanKoshaQueryError(f"Polars aggregation failed: {exc}") from exc
