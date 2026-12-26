"""Typed exceptions for NidaanKosha Parquet/Polars data access."""


class NidaanKoshaError(Exception):
    """Base exception for NidaanKosha data-access operations."""


class NidaanKoshaStorageError(NidaanKoshaError):
    """Raised when required Parquet shards or metadata files are missing or unreadable."""


class NidaanKoshaValidationError(NidaanKoshaError):
    """Raised when Parquet schema, query filters, or bounds fail validation."""


class NidaanKoshaQueryError(NidaanKoshaError):
    """Raised when Polars LazyFrame execution fails."""
