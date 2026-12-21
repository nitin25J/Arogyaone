"""Pydantic v2 request and response schemas for evidence-based facility comparison."""

from datetime import date

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import SourceSummary
from app.schemas.facility import FacilityLocationOut


class FacilityComparisonRequest(BaseModel):
    """Request payload for POST /api/v1/comparisons/facilities."""

    model_config = ConfigDict(extra="forbid")

    hospital_ids: list[str] = Field(
        min_length=2,
        max_length=5,
        description="Between 2 and 5 unique hospital_id values to compare",
    )

    @field_validator("hospital_ids")
    @classmethod
    def validate_hospital_ids_non_empty(cls, value: list[str]) -> list[str]:
        """Strip whitespace and reject empty hospital_id entries."""
        cleaned = [item.strip() for item in value]
        if any(not item for item in cleaned):
            raise ValueError("hospital_ids cannot contain empty values.")
        return cleaned


class FacilityComparisonItem(BaseModel):
    """Verified profile fields for one compared facility."""

    hospital_id: str
    source_serial_no: int
    hospital_name: str
    district: str
    state: str
    hospital_type: str
    empanelment_type: str
    hospital_contact: str
    application_status: str
    onboarded_convergence_scheme: bool
    submitted_date: date | None = None
    status_updated_date: date | None = None
    specialities_selected: list[str]
    current_specialities: list[str]
    upgraded_specialities: list[str]
    has_upgraded_specialities: bool
    specialty_count: int
    location: FacilityLocationOut
    accreditations_count: int
    accreditations_available: bool
    linked_professionals_count: int
    affiliations_available: bool
    source_id: str


class FacilityComparisonMatrix(BaseModel):
    """Verified cross-facility overlap without price or quality rankings."""

    facility_count: int
    districts: list[str]
    same_district: bool
    states: list[str]
    hospital_types: list[str]
    empanelment_types: list[str]
    shared_specialty_codes: list[str]
    unique_specialty_codes_by_hospital: dict[str, list[str]]
    ranking_applied: bool = False


class FacilityComparisonResponse(BaseModel):
    """Evidence-based comparison response exposing verified fields and data gaps."""

    facilities: list[FacilityComparisonItem]
    comparison_matrix: FacilityComparisonMatrix
    unavailable_comparison_fields: list[str]
    data_coverage_notices: list[str]
    sources: list[SourceSummary]
