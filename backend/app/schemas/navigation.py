"""Pydantic v2 request and response schemas for clinical specialty navigation."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


PopulationContext = Literal[
    "adult",
    "pediatric",
    "maternal",
    "elderly",
    "unspecified",
]


class SpecialtyRecommendationRequest(BaseModel):
    """Input payload for POST /api/v1/navigation/specialty-recommendations."""

    model_config = ConfigDict(extra="forbid")

    symptoms: list[str] = Field(
        min_length=1,
        max_length=10,
        description="Between 1 and 10 user-described symptom strings",
    )
    language: str = Field(
        default="en",
        min_length=2,
        max_length=16,
        description="Optional ISO language identifier (e.g. en, hi)",
    )
    population_context: PopulationContext = Field(
        default="unspecified",
        description="Optional population context for future clinical applicability rules",
    )

    @field_validator("symptoms")
    @classmethod
    def validate_symptoms(cls, value: list[str]) -> list[str]:
        """Strip whitespace, enforce length bounds, and deduplicate case-insensitively."""
        cleaned: list[str] = []
        seen: set[str] = set()
        for raw in value:
            norm = " ".join(raw.split())
            if not norm or len(norm) < 2 or len(norm) > 200:
                raise ValueError(
                    "Each symptom description must contain between 2 and 200 non-whitespace characters."
                )
            key = norm.lower()
            if key not in seen:
                seen.add(key)
                cleaned.append(norm)
        if not cleaned:
            raise ValueError("At least one non-empty symptom description is required.")
        return cleaned

    @field_validator("language")
    @classmethod
    def validate_language(cls, value: str) -> str:
        """Normalize language tag and reject empty values."""
        cleaned = value.strip().lower()
        if not cleaned or not cleaned.replace("-", "").isalpha():
            raise ValueError("language must be a valid alphabetic/hyphenated language code.")
        return cleaned


class ClinicalSourceCitation(BaseModel):
    """Verified clinical source metadata supporting an approved navigation mapping."""

    clinical_source_id: str
    source_title: str
    issuing_organization: str
    source_url: str | None = None
    source_document_version: str
    evidence_locator: str
    evidence_reference: str
    publication_date: date | None = None
    revision_date: date | None = None


class SpecialtyRecommendationItem(BaseModel):
    """Single approved deterministic specialty navigation entry."""

    symptom_id: str
    canonical_term: str
    specialty_id: str
    specialty_name: str
    approval_status: Literal["approved_for_production"]
    clinical_review_status: Literal["clinically_reviewed", "approved_for_production"]
    mapping_version: int
    source_citation: ClinicalSourceCitation


class SpecialtyRecommendationResponse(BaseModel):
    """Navigation response envelope when approved evidence exists in PostgreSQL."""

    routing_status: Literal["available", "no_matching_approved_concept"]
    is_medical_diagnosis: bool = False
    emergency_engine_status: Literal["disabled"] = "disabled"
    facility_matching_status: Literal["unavailable"] = "unavailable"
    recommendations: list[SpecialtyRecommendationItem] = Field(default_factory=list)
    matched_facilities: list[dict] = Field(default_factory=list)
    safety_notices: list[str] = Field(default_factory=list)
    disclaimer: str
