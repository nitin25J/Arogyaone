"""Pydantic schemas for ABDM healthcare professionals."""

from pydantic import BaseModel, Field

from app.schemas.common import SourceSummary


class ProfessionalListItem(BaseModel):
    """Healthcare professional record (unlinked from hospitals unless verified)."""

    doctor_id: str
    hp_id: str
    registration_number: str
    doctor_name: str
    doctor_category: str
    registering_council: str
    registration_year: int | None = None
    source_note: str | None = None
    hospital_affiliations: list[dict] = Field(default_factory=list)
    affiliations_available: bool
    source_id: str


class ProfessionalDetail(BaseModel):
    """Single healthcare professional detail with source provenance."""

    doctor_id: str
    hp_id: str
    registration_number: str
    doctor_name: str
    doctor_category: str
    registering_council: str
    registration_year: int | None = None
    source_note: str | None = None
    hospital_affiliations: list[dict] = Field(default_factory=list)
    affiliations_available: bool
    source: SourceSummary
