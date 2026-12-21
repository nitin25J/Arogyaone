"""Pydantic schemas for provenance sources and dataset metadata summary."""

from datetime import date

from pydantic import BaseModel, Field


class SourceItem(BaseModel):
    """Provenance record with dynamically calculated database counts."""

    source_id: str
    source_name: str
    original_url: str | None = None
    collection_date: date | None = None
    effective_date: date | None = None
    source_type: str
    pricing_scope: str | None = None
    record_count: int = Field(ge=0)
    table_counts: dict[str, int] = Field(default_factory=dict)


class SourceListResponse(BaseModel):
    """Non-paginated list of all verified data sources."""

    items: list[SourceItem]
    total_sources: int = Field(ge=0)


class DatasetCounts(BaseModel):
    """Live database record counts across all tables."""

    hospitals: int
    professionals: int
    medical_services: int
    diagnostic_prices: int
    procedure_prices: int
    active_procedure_prices: int
    medicine_prices: int
    priced_medicines: int
    zero_mrp_medicines: int
    affiliations: int
    accreditations: int
    sources: int


class DatasetCoverage(BaseModel):
    """Live geographic and capability coverage derived from PostgreSQL."""

    hospital_states: list[str]
    hospital_districts_count: int
    facilities_with_coordinates: int
    affiliations_available: bool
    accreditations_available: bool


class MetadataSummaryResponse(BaseModel):
    """Summary endpoint response for frontend initialization."""

    counts: DatasetCounts
    coverage: DatasetCoverage
