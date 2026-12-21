"""Service layer for fail-closed clinical specialty navigation."""

from __future__ import annotations

from datetime import date

from sqlalchemy import exists, func, or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.models import (
    CanonicalSpecialty,
    ClinicalReviewAuditLog,
    ClinicalSource,
    SymptomConcept,
    SymptomSpecialtyMapping,
)
from app.schemas.navigation import (
    ClinicalSourceCitation,
    SpecialtyRecommendationItem,
    SpecialtyRecommendationRequest,
    SpecialtyRecommendationResponse,
)


NAVIGATION_DISCLAIMER = (
    "Healthcare navigation support only. This service does not diagnose conditions, "
    "assign clinical severity, or prescribe treatments."
)


def _approved_mapping_filter(today: date) -> list:
    """Return strict SQLAlchemy filters requiring full clinical evidence and approval."""
    has_audit_review = exists(
        select(ClinicalReviewAuditLog.review_id).where(
            ClinicalReviewAuditLog.entity_type == "symptom_specialty_mapping",
            ClinicalReviewAuditLog.entity_id == SymptomSpecialtyMapping.mapping_id,
            ClinicalReviewAuditLog.verification_status.in_(
                ("clinically_reviewed", "approved_for_production")
            ),
        )
    )
    return [
        SymptomSpecialtyMapping.approval_status == "approved_for_production",
        SymptomSpecialtyMapping.clinical_review_status.in_(
            ("clinically_reviewed", "approved_for_production")
        ),
        SymptomSpecialtyMapping.evidence_reuse_status == "permitted",
        or_(
            SymptomSpecialtyMapping.effective_from.is_(None),
            SymptomSpecialtyMapping.effective_from <= today,
        ),
        or_(
            SymptomSpecialtyMapping.effective_until.is_(None),
            SymptomSpecialtyMapping.effective_until >= today,
        ),
        CanonicalSpecialty.specialty_status == "approved_for_production",
        SymptomConcept.verification_status == "approved_for_production",
        ClinicalSource.source_verification_status == "verified",
        ClinicalSource.reuse_permission_status == "permitted",
        has_audit_review,
    ]


def get_specialty_recommendations(
    db: Session,
    payload: SpecialtyRecommendationRequest,
) -> SpecialtyRecommendationResponse:
    """Return only clinician-approved, source-verified specialty mappings or fail closed (503)."""
    today = date.today()
    base_filters = _approved_mapping_filter(today)

    approved_count = int(
        db.execute(
            select(func.count(SymptomSpecialtyMapping.mapping_id))
            .join(
                SymptomConcept,
                SymptomSpecialtyMapping.symptom_id == SymptomConcept.symptom_id,
            )
            .join(
                CanonicalSpecialty,
                SymptomSpecialtyMapping.specialty_id == CanonicalSpecialty.specialty_id,
            )
            .join(
                ClinicalSource,
                SymptomSpecialtyMapping.source_id == ClinicalSource.clinical_source_id,
            )
            .where(*base_filters)
        ).scalar_one()
    )

    if approved_count == 0:
        raise AppException(
            status_code=503,
            code="CLINICAL_ROUTING_NOT_CONFIGURED",
            message=(
                "Clinical specialty navigation is currently unavailable because no "
                "production-approved symptom-to-specialty mappings exist in PostgreSQL."
            ),
            details={
                "routing_status": "unavailable",
                "emergency_engine_status": "disabled",
                "facility_matching_status": "unavailable",
                "recommendations": [],
            },
        )

    lowered_terms = [term.lower() for term in payload.symptoms]
    rows = db.execute(
        select(
            SymptomSpecialtyMapping,
            SymptomConcept,
            CanonicalSpecialty,
            ClinicalSource,
        )
        .join(
            SymptomConcept,
            SymptomSpecialtyMapping.symptom_id == SymptomConcept.symptom_id,
        )
        .join(
            CanonicalSpecialty,
            SymptomSpecialtyMapping.specialty_id == CanonicalSpecialty.specialty_id,
        )
        .join(
            ClinicalSource,
            SymptomSpecialtyMapping.source_id == ClinicalSource.clinical_source_id,
        )
        .where(
            *base_filters,
            func.lower(SymptomConcept.language) == payload.language,
            func.lower(SymptomConcept.canonical_term).in_(lowered_terms),
        )
        .order_by(
            SymptomConcept.canonical_term.asc(),
            CanonicalSpecialty.canonical_name.asc(),
            SymptomSpecialtyMapping.mapping_version.desc(),
        )
    ).all()

    items: list[SpecialtyRecommendationItem] = [
        SpecialtyRecommendationItem(
            symptom_id=sym.symptom_id,
            canonical_term=sym.canonical_term,
            specialty_id=spec.specialty_id,
            specialty_name=spec.canonical_name,
            approval_status=mapping.approval_status,  # type: ignore[arg-type]
            clinical_review_status=mapping.clinical_review_status,  # type: ignore[arg-type]
            mapping_version=mapping.mapping_version,
            source_citation=ClinicalSourceCitation(
                clinical_source_id=src.clinical_source_id,
                source_title=src.source_title,
                issuing_organization=src.issuing_organization,
                source_url=src.source_url,
                source_document_version=mapping.source_document_version,
                evidence_locator=mapping.evidence_locator,
                evidence_reference=mapping.evidence_reference,
                publication_date=src.publication_date,
                revision_date=src.revision_date,
            ),
        )
        for mapping, sym, spec, src in rows
    ]

    return SpecialtyRecommendationResponse(
        routing_status="available" if items else "no_matching_approved_concept",
        is_medical_diagnosis=False,
        emergency_engine_status="disabled",
        facility_matching_status="unavailable",
        recommendations=items,
        matched_facilities=[],
        safety_notices=[
            "Emergency red-flag assessment is currently disabled in this environment.",
            "Facility matching is unavailable until verified specialty dictionaries and facility service catalogs exist.",
        ],
        disclaimer=NAVIGATION_DISCLAIMER,
    )
