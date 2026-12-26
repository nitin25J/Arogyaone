"""NidaanKosha Polars/Parquet read-only data access layer."""

from clinical_engine.data_access.nidaankosha.exceptions import (
    NidaanKoshaError,
    NidaanKoshaQueryError,
    NidaanKoshaStorageError,
    NidaanKoshaValidationError,
)
from clinical_engine.data_access.nidaankosha.metadata import (
    NidaanKoshaMetadata,
    load_nidaankosha_metadata,
)
from clinical_engine.data_access.nidaankosha.query_service import NidaanKoshaQueryService
from clinical_engine.data_access.nidaankosha.reader import NidaanKoshaParquetReader
from clinical_engine.data_access.nidaankosha.repository import NidaanKoshaRepository
from clinical_engine.data_access.nidaankosha.schema import (
    EXPECTED_ARROW_TYPES,
    NIDAANKOSHA_COLUMNS,
    validate_parquet_schema,
)

__all__ = [
    "EXPECTED_ARROW_TYPES",
    "NIDAANKOSHA_COLUMNS",
    "NidaanKoshaError",
    "NidaanKoshaMetadata",
    "NidaanKoshaParquetReader",
    "NidaanKoshaQueryError",
    "NidaanKoshaQueryService",
    "NidaanKoshaRepository",
    "NidaanKoshaStorageError",
    "NidaanKoshaValidationError",
    "load_nidaankosha_metadata",
    "validate_parquet_schema",
]
