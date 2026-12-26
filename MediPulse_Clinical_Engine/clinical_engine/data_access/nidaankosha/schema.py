"""Schema definitions and validation for NidaanKosha-100k-V1.0 Parquet shards."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Tuple

import pyarrow.parquet as pq

from clinical_engine.data_access.nidaankosha.exceptions import (
    NidaanKoshaStorageError,
    NidaanKoshaValidationError,
)


NIDAANKOSHA_COLUMNS: Tuple[str, ...] = (
    "document_id",
    "age",
    "gender",
    "test_name",
    "display_ranges",
    "value",
    "unit",
    "specimen",
    "loinc",
)

EXPECTED_ARROW_TYPES: Dict[str, Tuple[str, ...]] = {
    "document_id": ("string", "large_string"),
    "age": ("int64", "int32"),
    "gender": ("string", "large_string"),
    "test_name": ("string", "large_string"),
    "display_ranges": ("string", "large_string"),
    "value": ("string", "large_string"),
    "unit": ("string", "large_string"),
    "specimen": ("string", "large_string"),
    "loinc": ("string", "large_string"),
}


def validate_parquet_schema(parquet_path: Path) -> Dict[str, str]:
    """Validate a NidaanKosha Parquet file's columns and types using PyArrow metadata."""
    try:
        pf = pq.ParquetFile(parquet_path)
    except Exception as exc:
        raise NidaanKoshaStorageError(
            f"Failed to open Parquet shard '{parquet_path.name}': {exc}"
        ) from exc

    schema_map = {field.name: str(field.type) for field in pf.schema_arrow}
    missing = [col for col in NIDAANKOSHA_COLUMNS if col not in schema_map]
    if missing:
        raise NidaanKoshaValidationError(
            f"Parquet shard '{parquet_path.name}' missing required columns: {missing}"
        )

    for col, allowed_types in EXPECTED_ARROW_TYPES.items():
        actual_type = schema_map[col]
        if actual_type not in allowed_types:
            raise NidaanKoshaValidationError(
                f"Column '{col}' in '{parquet_path.name}' has unexpected type '{actual_type}' "
                f"(expected one of {allowed_types})."
            )

    return schema_map
