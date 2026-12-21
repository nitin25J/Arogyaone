"""Pydantic schemas for hospital facility discovery."""

from datetime import date

from pydantic import BaseModel, Field

from app.schemas.common import SourceSummary


class FacilityLocationOut(BaseModel):
    """Facility geographic metadata with explicit nullability for missing fields."""

    address: str | None = None
    locality: str | None = None
    district: str
    state: str
    pin_code: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    has_coordinates: bool


class FacilityListItem(BaseModel):
    """Summary hospital record returned in paginated facility searches."""

    hospital_id: str
    source_serial_no: int
    hospital_name: str
    hospital_type: str
    empanelment_type: str
    hospital_contact: str
    application_status: str
    current_specialities: list[str]
    upgraded_specialities: list[str]
    onboarded_convergence_scheme: bool
    location: FacilityLocationOut
    source_id: str


class FacilityDetail(BaseModel):
    """Full hospital detail with verified accreditation and affiliation availability."""

    hospital_id: str
    source_serial_no: int
    hospital_name: str
    hospital_type: str
    empanelment_type: str
    hospital_contact: str
    application_status: str
    specialities_selected: list[str]
    current_specialities: list[str]
    upgraded_specialities: list[str]
    onboarded_convergence_scheme: bool
    submitted_date: date | None = None
    status_updated_date: date | None = None
    location: FacilityLocationOut
    accreditations: list[dict] = Field(default_factory=list)
    accreditations_available: bool
    linked_professionals: list[dict] = Field(default_factory=list)
    affiliations_available: bool
    source: SourceSummary


class FacilityFacetsResponse(BaseModel):
    """Dynamic filter facet values derived from PostgreSQL."""

    districts: list[str]
    states: list[str]
    hospital_types: list[str]
    empanelment_types: list[str]
    specialty_codes: list[str]
