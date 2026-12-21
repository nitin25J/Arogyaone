"""Clinical governance lifecycle, authorization guards, and immutable review audit service."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.models import (
    CanonicalSpecialty,
    ClinicalReviewAuditLog,
    ClinicalSource,
    EmergencyRedFlagRule,
    FacilitySpecialtyCodeDictionary,
    SymptomConcept,
    SymptomSpecialtyMapping,
)


ALLOWED_LIFECYCLE_TRANSITIONS: dict[str, set[str]] = {
    "unverified_pending_review": {"source_supported", "deprecated_superseded"},
    "source_supported": {
        "clinically_reviewed",
        "unverified_pending_review",
        "deprecated_superseded",
    },
    "clinically_reviewed": {
        "approved_for_production",
        "unverified_pending_review",
        "deprecated_superseded",
    },
    "approved_for_production": {"deprecated_superseded"},
    "deprecated_superseded": set(),
}


@dataclass(frozen=True)
class ClinicalAuthorizationContext:
    """Verified server-side clinical reviewer/admin authorization context."""

    is_authenticated: bool
    has_clinical_governance_role: bool
    reviewer_identifier: str | None = None
    reviewer_qualification: str | None = None
    submitted_by_identifier: str | None = None


def require_clinical_governance_authorization(
    auth_ctx: ClinicalAuthorizationContext | None,
    *,
    settings: Settings | None = None,
) -> ClinicalAuthorizationContext:
    """Fail closed unless governance is explicitly enabled and caller is verified."""
    cfg = settings or get_settings()
    if not cfg.clinical_governance_enabled:
        raise AppException(
            status_code=403,
            code="CLINICAL_GOVERNANCE_DISABLED",
            message=(
                "Clinical governance management operations are disabled until verified "
                "authentication and clinical authorization are configured."
            ),
        )
    if auth_ctx is None or not auth_ctx.is_authenticated:
        raise AppException(
            status_code=401,
            code="UNAUTHORIZED",
            message="Verified authentication is required for clinical governance operations.",
        )
    if not auth_ctx.has_clinical_governance_role:
        raise AppException(
            status_code=403,
            code="FORBIDDEN",
            message="Caller lacks verified clinical governance authorization.",
        )
    if (
        not auth_ctx.reviewer_identifier
        or not auth_ctx.reviewer_identifier.strip()
        or not auth_ctx.reviewer_qualification
        or not auth_ctx.reviewer_qualification.strip()
    ):
        raise AppException(
            status_code=403,
            code="FORBIDDEN",
            message="Qualified reviewer identifier and credential qualification are required.",
        )
    if (
        auth_ctx.submitted_by_identifier
        and auth_ctx.submitted_by_identifier.strip() == auth_ctx.reviewer_identifier.strip()
    ):
        raise AppException(
            status_code=403,
            code="SELF_APPROVAL_FORBIDDEN",
            message="Submitters cannot self-approve their own clinical mappings or rules.",
        )
    return auth_ctx


def validate_lifecycle_transition(current_status: str, target_status: str) -> None:
    """Enforce deterministic clinical approval lifecycle transitions."""
    if current_status not in ALLOWED_LIFECYCLE_TRANSITIONS:
        raise AppException(
            status_code=422,
            code="INVALID_LIFECYCLE_STATE",
            message=f"Unknown current lifecycle status '{current_status}'.",
        )
    if target_status not in ALLOWED_LIFECYCLE_TRANSITIONS:
        raise AppException(
            status_code=422,
            code="INVALID_LIFECYCLE_STATE",
            message=f"Unknown target lifecycle status '{target_status}'.",
        )
    if target_status not in ALLOWED_LIFECYCLE_TRANSITIONS[current_status]:
        raise AppException(
            status_code=409,
            code="INVALID_LIFECYCLE_TRANSITION",
            message=(
                f"Transition from '{current_status}' to '{target_status}' is not permitted."
            ),
        )


def _record_audit_entry(
    db: Session,
    *,
    entity_type: str,
    entity_id: str,
    auth_ctx: ClinicalAuthorizationContext,
    verification_status: str,
    review_decision: str,
    review_notes: str | None = None,
) -> ClinicalReviewAuditLog:
    """Insert an append-only audit log entry without overwriting history."""
    entry = ClinicalReviewAuditLog(
        review_id=f"rev_{uuid.uuid4().hex[:16]}",
        entity_type=entity_type,
        entity_id=entity_id,
        reviewer_identifier=auth_ctx.reviewer_identifier.strip(),  # type: ignore[union-attr]
        reviewer_qualification=auth_ctx.reviewer_qualification.strip(),  # type: ignore[union-attr]
        verification_status=verification_status,
        review_decision=review_decision,
        review_notes=review_notes,
        reviewed_at=datetime.now(timezone.utc),
    )
    db.add(entry)
    return entry


def update_review_audit_log_forbidden() -> None:
    """Explicit guard ensuring review history cannot be overwritten or deleted."""
    raise AppException(
        status_code=409,
        code="IMMUTABLE_AUDIT_LOG",
        message="Clinical review audit log entries are append-only and cannot be modified.",
    )


def transition_symptom_mapping_status(
    db: Session,
    *,
    mapping_id: str,
    target_status: str,
    review_decision: str,
    auth_ctx: ClinicalAuthorizationContext | None,
    review_notes: str | None = None,
    settings: Settings | None = None,
) -> SymptomSpecialtyMapping:
    """Validate and apply an authorized lifecycle transition on a symptom-specialty mapping."""
    verified_ctx = require_clinical_governance_authorization(auth_ctx, settings=settings)

    row = db.execute(
        select(SymptomSpecialtyMapping, ClinicalSource)
        .join(
            ClinicalSource,
            SymptomSpecialtyMapping.source_id == ClinicalSource.clinical_source_id,
        )
        .where(SymptomSpecialtyMapping.mapping_id == mapping_id)
    ).first()
    if row is None:
        raise AppException(
            status_code=404,
            code="RESOURCE_NOT_FOUND",
            message=f"Symptom mapping '{mapping_id}' was not found.",
        )

    mapping, src = row
    validate_lifecycle_transition(mapping.approval_status, target_status)

    if not mapping.evidence_locator.strip() or not mapping.evidence_reference.strip():
        raise AppException(
            status_code=422,
            code="MISSING_CLINICAL_EVIDENCE",
            message="Evidence locator and evidence reference are required before review.",
        )

    if target_status == "approved_for_production":
        if src.source_verification_status != "verified":
            raise AppException(
                status_code=409,
                code="UNVERIFIED_CLINICAL_SOURCE",
                message="Production approval requires a verified clinical source.",
            )
        if (
            src.reuse_permission_status != "permitted"
            or mapping.evidence_reuse_status != "permitted"
        ):
            raise AppException(
                status_code=409,
                code="RESTRICTED_SOURCE_REUSE",
                message="Restricted source content cannot be approved without documented reuse permission.",
            )
        prior_review = db.execute(
            select(ClinicalReviewAuditLog.review_id)
            .where(
                ClinicalReviewAuditLog.entity_type == "symptom_specialty_mapping",
                ClinicalReviewAuditLog.entity_id == mapping.mapping_id,
                ClinicalReviewAuditLog.verification_status == "clinically_reviewed",
            )
            .limit(1)
        ).first()
        if prior_review is None and mapping.clinical_review_status != "clinically_reviewed":
            raise AppException(
                status_code=409,
                code="CLINICAL_REVIEW_REQUIRED",
                message="A recorded clinical review is required before production approval.",
            )

    if target_status == "clinically_reviewed":
        mapping.clinical_review_status = "clinically_reviewed"
    elif target_status == "approved_for_production":
        mapping.clinical_review_status = "approved_for_production"
    elif target_status == "deprecated_superseded":
        mapping.clinical_review_status = "deprecated_superseded"
    else:
        mapping.clinical_review_status = target_status

    mapping.approval_status = target_status
    _record_audit_entry(
        db,
        entity_type="symptom_specialty_mapping",
        entity_id=mapping.mapping_id,
        auth_ctx=verified_ctx,
        verification_status=target_status,
        review_decision=review_decision,
        review_notes=review_notes,
    )
    db.flush()
    return mapping


def create_new_mapping_version(
    db: Session,
    *,
    previous_mapping_id: str,
    new_mapping_id: str,
    source_id: str,
    source_document_version: str,
    evidence_locator: str,
    evidence_reference: str,
    evidence_reuse_status: str,
    auth_ctx: ClinicalAuthorizationContext | None,
    effective_from: date | None = None,
    effective_until: date | None = None,
    settings: Settings | None = None,
) -> SymptomSpecialtyMapping:
    """Create a fresh unverified version when an approved mapping needs modification."""
    verified_ctx = require_clinical_governance_authorization(auth_ctx, settings=settings)

    prev = db.execute(
        select(SymptomSpecialtyMapping).where(
            SymptomSpecialtyMapping.mapping_id == previous_mapping_id
        )
    ).scalar_one_or_none()
    if prev is None:
        raise AppException(
            status_code=404,
            code="RESOURCE_NOT_FOUND",
            message=f"Prior symptom mapping '{previous_mapping_id}' was not found.",
        )

    new_mapping = SymptomSpecialtyMapping(
        mapping_id=new_mapping_id,
        symptom_id=prev.symptom_id,
        specialty_id=prev.specialty_id,
        source_id=source_id,
        source_document_version=source_document_version,
        evidence_locator=evidence_locator,
        evidence_reference=evidence_reference,
        evidence_reuse_status=evidence_reuse_status,
        clinical_review_status="unverified_pending_review",
        approval_status="unverified_pending_review",
        mapping_version=prev.mapping_version + 1,
        effective_from=effective_from,
        effective_until=effective_until,
    )
    db.add(new_mapping)
    _record_audit_entry(
        db,
        entity_type="symptom_specialty_mapping",
        entity_id=new_mapping.mapping_id,
        auth_ctx=verified_ctx,
        verification_status="unverified_pending_review",
        review_decision="reject_keep_unverified",
        review_notes=f"Created v{new_mapping.mapping_version} superseding draft of {previous_mapping_id}.",
    )
    db.flush()
    return new_mapping


def transition_emergency_rule_status(
    db: Session,
    *,
    rule_id: str,
    target_status: str,
    review_decision: str,
    auth_ctx: ClinicalAuthorizationContext | None,
    review_notes: str | None = None,
    settings: Settings | None = None,
) -> EmergencyRedFlagRule:
    """Validate and apply an authorized lifecycle transition on an emergency red-flag rule."""
    verified_ctx = require_clinical_governance_authorization(auth_ctx, settings=settings)

    row = db.execute(
        select(EmergencyRedFlagRule, ClinicalSource)
        .join(
            ClinicalSource,
            EmergencyRedFlagRule.source_id == ClinicalSource.clinical_source_id,
        )
        .where(EmergencyRedFlagRule.rule_id == rule_id)
    ).first()
    if row is None:
        raise AppException(
            status_code=404,
            code="RESOURCE_NOT_FOUND",
            message=f"Emergency red-flag rule '{rule_id}' was not found.",
        )

    rule, src = row
    validate_lifecycle_transition(rule.approval_status, target_status)

    if target_status == "approved_for_production":
        if src.source_verification_status != "verified" or src.reuse_permission_status != "permitted":
            raise AppException(
                status_code=409,
                code="RESTRICTED_OR_UNVERIFIED_SOURCE",
                message="Emergency rule approval requires a verified source with reuse permission.",
            )
        prior_review = db.execute(
            select(ClinicalReviewAuditLog.review_id)
            .where(
                ClinicalReviewAuditLog.entity_type == "emergency_red_flag_rule",
                ClinicalReviewAuditLog.entity_id == rule.rule_id,
                ClinicalReviewAuditLog.verification_status == "clinically_reviewed",
            )
            .limit(1)
        ).first()
        if prior_review is None and rule.clinical_review_status != "clinically_reviewed":
            raise AppException(
                status_code=409,
                code="CLINICAL_REVIEW_REQUIRED",
                message="Qualified clinical approval is required before activating an emergency rule.",
            )

    rule.clinical_review_status = (
        target_status
        if target_status in {"clinically_reviewed", "approved_for_production", "deprecated_superseded"}
        else rule.clinical_review_status
    )
    rule.approval_status = target_status
    _record_audit_entry(
        db,
        entity_type="emergency_red_flag_rule",
        entity_id=rule.rule_id,
        auth_ctx=verified_ctx,
        verification_status=target_status,
        review_decision=review_decision,
        review_notes=review_notes,
    )
    db.flush()
    return rule


def get_entity_review_history(
    db: Session,
    *,
    entity_type: str,
    entity_id: str,
) -> list[ClinicalReviewAuditLog]:
    """Return full chronological audit log entries for a clinical entity."""
    return list(
        db.execute(
            select(ClinicalReviewAuditLog)
            .where(
                ClinicalReviewAuditLog.entity_type == entity_type,
                ClinicalReviewAuditLog.entity_id == entity_id,
            )
            .order_by(ClinicalReviewAuditLog.reviewed_at.asc())
        )
        .scalars()
        .all()
    )


def ensure_canonical_entities_imported_cleanly(db: Session) -> dict[str, int]:
    """Return read-only counts across all seven clinical navigation tables."""
    models_map = (
        ("clinical_sources", ClinicalSource, ClinicalSource.clinical_source_id),
        ("canonical_specialties", CanonicalSpecialty, CanonicalSpecialty.specialty_id),
        ("symptom_concepts", SymptomConcept, SymptomConcept.symptom_id),
        ("symptom_specialty_mappings", SymptomSpecialtyMapping, SymptomSpecialtyMapping.mapping_id),
        ("emergency_red_flag_rules", EmergencyRedFlagRule, EmergencyRedFlagRule.rule_id),
        ("clinical_review_audit_log", ClinicalReviewAuditLog, ClinicalReviewAuditLog.review_id),
        ("facility_specialty_code_dictionary", FacilitySpecialtyCodeDictionary, FacilitySpecialtyCodeDictionary.dictionary_id),
    )
    from sqlalchemy import func

    return {
        name: int(db.execute(select(func.count(pk_col))).scalar_one())
        for name, _model, pk_col in models_map
    }
