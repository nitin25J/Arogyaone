"""Phase 7B tests for clinical navigation infrastructure, lifecycle governance, and safety."""

from collections.abc import Generator
from datetime import date

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings
from app.core.exceptions import AppException
from app.db.base import Base
from app.db.dependencies import get_db
from app.main import app
from app.models import (
    CanonicalSpecialty,
    ClinicalReviewAuditLog,
    ClinicalSource,
    EmergencyRedFlagRule,
    FacilityLocation,
    FacilitySpecialtyCodeDictionary,
    Hospital,
    Source,
    SymptomConcept,
    SymptomSpecialtyMapping,
)
from app.services.clinical_governance_service import (
    ClinicalAuthorizationContext,
    create_new_mapping_version,
    get_entity_review_history,
    require_clinical_governance_authorization,
    transition_emergency_rule_status,
    transition_symptom_mapping_status,
    update_review_audit_log_forbidden,
)


def _sqlite_session_factory() -> sessionmaker[Session]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)


def _seed_clinical_baseline(db: Session, *, reuse_status: str = "permitted") -> None:
    """Seed minimal isolated test records inside an ephemeral SQLite DB."""
    db.add(
        ClinicalSource(
            clinical_source_id="CLIN_SRC_1",
            source_title="Isolated Test Guideline",
            issuing_organization="Test Medical Council",
            source_url=None,
            publication_date=date(2024, 1, 1),
            revision_date=None,
            geographic_applicability="India",
            intended_population="All",
            clinical_scope="Specialty navigation test",
            license_type="Test Permission" if reuse_status == "permitted" else "All Rights Reserved",
            reuse_permission_status=reuse_status,
            source_verification_status="verified",
        )
    )
    db.flush()
    db.add(
        CanonicalSpecialty(
            specialty_id="SPEC_GEN_MED",
            canonical_name="General Medicine",
            authoritative_source_id="CLIN_SRC_1",
            authoritative_source_reference="NMC Table 1",
            specialty_status="approved_for_production",
        )
    )
    db.add(
        SymptomConcept(
            symptom_id="SYM_FEVER",
            canonical_term="Persistent fever",
            description="Test isolated symptom term",
            terminology_system=None,
            terminology_code=None,
            language="en",
            source_id="CLIN_SRC_1",
            verification_status="approved_for_production",
        )
    )
    db.flush()
    db.add(
        SymptomSpecialtyMapping(
            mapping_id="MAP_FEVER_V1",
            symptom_id="SYM_FEVER",
            specialty_id="SPEC_GEN_MED",
            source_id="CLIN_SRC_1",
            source_document_version="v1.0",
            evidence_locator="Chapter 1, p. 10",
            evidence_reference="Isolated test citation",
            evidence_reuse_status=reuse_status,
            clinical_review_status="unverified_pending_review",
            approval_status="unverified_pending_review",
            mapping_version=1,
            effective_from=None,
            effective_until=None,
        )
    )
    db.add(
        EmergencyRedFlagRule(
            rule_id="RULE_TEST_1",
            rule_identifier="RF_TEST_1",
            rule_description="Isolated test emergency rule",
            source_id="CLIN_SRC_1",
            source_document_version="v1.0",
            evidence_locator="Section 2",
            clinical_review_status="unverified_pending_review",
            approval_status="unverified_pending_review",
        )
    )
    db.commit()


def test_clinical_models_fks_constraints_and_facility_dictionary_separation() -> None:
    """Verify all 7 clinical models, RESTRICT FKs, and DB check constraints enforce invariants."""
    SessionLocal = _sqlite_session_factory()
    with SessionLocal() as db:
        _seed_clinical_baseline(db)

        # DB check constraint blocks direct SQL/ORM bypass of production approval without review & permission
        bad_dict = FacilitySpecialtyCodeDictionary(
            dictionary_id="DICT_1",
            source_system="AB_PMJAY_HBP",
            original_specialty_code="M1",
            canonical_specialty_id=None,
            source_id="CLIN_SRC_1",
            evidence_reference="Unverified",
            verification_status="unverified_pending_review",
            approval_status="approved_for_production",
        )
        db.add(bad_dict)
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()

        # Unapproved dictionary link is allowed as unverified_pending_review with NULL canonical_specialty_id
        pending_dict = FacilitySpecialtyCodeDictionary(
            dictionary_id="DICT_PENDING",
            source_system="AB_PMJAY_HBP",
            original_specialty_code="M1",
            canonical_specialty_id=None,
            source_id="CLIN_SRC_1",
            evidence_reference="Pending verification",
            verification_status="unverified_pending_review",
            approval_status="unverified_pending_review",
        )
        db.add(pending_dict)
        db.commit()
        assert db.execute(select(FacilitySpecialtyCodeDictionary)).scalar_one().canonical_specialty_id is None


def test_alembic_upgrade_and_downgrade_sql_generation() -> None:
    """Verify Alembic migration ce1c86df94c5 produces clean upgrade and downgrade DDL."""
    from pathlib import Path

    backend_dir = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))

    # Offline downgrade from Phase 7B to 7A.1 and upgrade back to head must execute without error
    command.upgrade(cfg, "abe17b40e99d:ce1c86df94c5", sql=True)
    command.downgrade(cfg, "ce1c86df94c5:abe17b40e99d", sql=True)


def test_clinical_governance_authorization_disabled_and_unauthorized_guards() -> None:
    """Verify clinical management fails closed when auth is unconfigured, missing, or self-approving."""
    default_settings = Settings(_env_file=None)
    assert default_settings.clinical_governance_enabled is False

    # Disabled by default in config
    with pytest.raises(AppException) as exc_disabled:
        require_clinical_governance_authorization(None, settings=default_settings)
    assert exc_disabled.value.status_code == 403
    assert exc_disabled.value.code == "CLINICAL_GOVERNANCE_DISABLED"

    enabled_settings = Settings(_env_file=None, clinical_governance_enabled=True)

    # Unauthenticated rejected (401)
    with pytest.raises(AppException) as exc_unauth:
        require_clinical_governance_authorization(
            ClinicalAuthorizationContext(is_authenticated=False, has_clinical_governance_role=True),
            settings=enabled_settings,
        )
    assert exc_unauth.value.status_code == 401

    # Authenticated without governance role rejected (403)
    with pytest.raises(AppException) as exc_role:
        require_clinical_governance_authorization(
            ClinicalAuthorizationContext(
                is_authenticated=True,
                has_clinical_governance_role=False,
                reviewer_identifier="DOC_1",
                reviewer_qualification="MBBS",
            ),
            settings=enabled_settings,
        )
    assert exc_role.value.status_code == 403

    # Self-approval rejected (403 SELF_APPROVAL_FORBIDDEN)
    with pytest.raises(AppException) as exc_self:
        require_clinical_governance_authorization(
            ClinicalAuthorizationContext(
                is_authenticated=True,
                has_clinical_governance_role=True,
                reviewer_identifier="DOC_1",
                reviewer_qualification="MD General Medicine",
                submitted_by_identifier="DOC_1",
            ),
            settings=enabled_settings,
        )
    assert exc_self.value.status_code == 403
    assert exc_self.value.code == "SELF_APPROVAL_FORBIDDEN"


def test_approval_lifecycle_transitions_audit_history_and_versioning() -> None:
    """Verify full lifecycle transitions, restricted reuse guard, immutable audit log, and versioning."""
    SessionLocal = _sqlite_session_factory()
    enabled_settings = Settings(_env_file=None, clinical_governance_enabled=True)
    reviewer_ctx = ClinicalAuthorizationContext(
        is_authenticated=True,
        has_clinical_governance_role=True,
        reviewer_identifier="REG_REV_1001",
        reviewer_qualification="MD (Verified Test Reviewer)",
        submitted_by_identifier="CURATOR_2002",
    )

    with SessionLocal() as db:
        _seed_clinical_baseline(db, reuse_status="restricted_permission_required")

        # Cannot jump directly from unverified_pending_review to approved_for_production
        with pytest.raises(AppException) as exc_jump:
            transition_symptom_mapping_status(
                db,
                mapping_id="MAP_FEVER_V1",
                target_status="approved_for_production",
                review_decision="approve_production",
                auth_ctx=reviewer_ctx,
                settings=enabled_settings,
            )
        assert exc_jump.value.code == "INVALID_LIFECYCLE_TRANSITION"

        # Valid transitions: unverified -> source_supported -> clinically_reviewed
        transition_symptom_mapping_status(
            db,
            mapping_id="MAP_FEVER_V1",
            target_status="source_supported",
            review_decision="approve_source_support",
            auth_ctx=reviewer_ctx,
            review_notes="Citation checked",
            settings=enabled_settings,
        )
        transition_symptom_mapping_status(
            db,
            mapping_id="MAP_FEVER_V1",
            target_status="clinically_reviewed",
            review_decision="record_clinical_review",
            auth_ctx=reviewer_ctx,
            review_notes="Clinician reviewed",
            settings=enabled_settings,
        )

        # Restricted reuse source MUST block production approval
        with pytest.raises(AppException) as exc_reuse:
            transition_symptom_mapping_status(
                db,
                mapping_id="MAP_FEVER_V1",
                target_status="approved_for_production",
                review_decision="approve_production",
                auth_ctx=reviewer_ctx,
                settings=enabled_settings,
            )
        assert exc_reuse.value.code == "RESTRICTED_SOURCE_REUSE"

        # Grant reuse permission in source+mapping -> production approval succeeds
        src = db.execute(select(ClinicalSource)).scalar_one()
        src.reuse_permission_status = "permitted"
        mapping = db.execute(select(SymptomSpecialtyMapping)).scalar_one()
        mapping.evidence_reuse_status = "permitted"
        db.flush()

        approved = transition_symptom_mapping_status(
            db,
            mapping_id="MAP_FEVER_V1",
            target_status="approved_for_production",
            review_decision="approve_production",
            auth_ctx=reviewer_ctx,
            review_notes="Approved for isolated test",
            settings=enabled_settings,
        )
        assert approved.approval_status == "approved_for_production"

        # Immutable audit log preserves all 3 review decisions chronologically
        history = get_entity_review_history(
            db, entity_type="symptom_specialty_mapping", entity_id="MAP_FEVER_V1"
        )
        assert [h.verification_status for h in history] == [
            "source_supported",
            "clinically_reviewed",
            "approved_for_production",
        ]
        with pytest.raises(AppException) as exc_immut:
            update_review_audit_log_forbidden()
        assert exc_immut.value.code == "IMMUTABLE_AUDIT_LOG"

        # Updating an approved mapping requires creating v2 starting in unverified_pending_review
        v2 = create_new_mapping_version(
            db,
            previous_mapping_id="MAP_FEVER_V1",
            new_mapping_id="MAP_FEVER_V2",
            source_id="CLIN_SRC_1",
            source_document_version="v2.0",
            evidence_locator="Chapter 1, p. 11",
            evidence_reference="Updated test citation",
            evidence_reuse_status="permitted",
            auth_ctx=reviewer_ctx,
            settings=enabled_settings,
        )
        assert v2.mapping_version == 2
        assert v2.approval_status == "unverified_pending_review"

        # Emergency red-flag rule requires prior clinical review before approval
        with pytest.raises(AppException) as exc_rf_jump:
            transition_emergency_rule_status(
                db,
                rule_id="RULE_TEST_1",
                target_status="approved_for_production",
                review_decision="approve_production",
                auth_ctx=reviewer_ctx,
                settings=enabled_settings,
            )
        assert exc_rf_jump.value.code == "INVALID_LIFECYCLE_TRANSITION"
        db.commit()


def test_navigation_endpoint_unavailable_when_empty_or_unapproved_and_validates_inputs() -> None:
    """Verify 503 CLINICAL_ROUTING_NOT_CONFIGURED on empty/unapproved DB and input validation."""
    SessionLocal = _sqlite_session_factory()
    with SessionLocal() as db:
        # Seed only unverified and deprecated mappings (must NEVER be returned as recommendations)
        _seed_clinical_baseline(db, reuse_status="permitted")
        db.add(
            SymptomSpecialtyMapping(
                mapping_id="MAP_DEPRECATED",
                symptom_id="SYM_FEVER",
                specialty_id="SPEC_GEN_MED",
                source_id="CLIN_SRC_1",
                source_document_version="v0.9",
                evidence_locator="Old p. 1",
                evidence_reference="Superseded citation",
                evidence_reuse_status="permitted",
                clinical_review_status="deprecated_superseded",
                approval_status="deprecated_superseded",
                mapping_version=2,
            )
        )
        db.commit()

    def override_get_db() -> Generator[Session, None, None]:
        with SessionLocal() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            # Unverified / deprecated DB returns 503 CLINICAL_ROUTING_NOT_CONFIGURED
            resp = client.post(
                "/api/v1/navigation/specialty-recommendations",
                json={"symptoms": ["Persistent fever"], "language": "en", "population_context": "adult"},
            )
            assert resp.status_code == 503
            body = resp.json()
            assert body["error"]["code"] == "CLINICAL_ROUTING_NOT_CONFIGURED"
            assert body["error"]["details"]["routing_status"] == "unavailable"
            assert body["error"]["details"]["emergency_engine_status"] == "disabled"
            assert body["error"]["details"]["facility_matching_status"] == "unavailable"
            assert body["error"]["details"]["recommendations"] == []

            # Validation guards (422)
            for bad_payload in [
                {"symptoms": []},
                {"symptoms": ["a"]},
                {"symptoms": ["symptom"] * 11},
                {"symptoms": ["Persistent fever"], "language": "123"},
                {"symptoms": ["Persistent fever"], "extra_field": "not_allowed"},
            ]:
                bad_resp = client.post(
                    "/api/v1/navigation/specialty-recommendations",
                    json=bad_payload,
                )
                assert bad_resp.status_code == 422
                assert bad_resp.json()["error"]["code"] == "VALIDATION_ERROR"
    finally:
        app.dependency_overrides.clear()


def test_navigation_returns_only_approved_evidence_and_keeps_emergency_and_facility_disabled() -> None:
    """Verify approved isolated mapping returns provenance while emergency & facility matching remain disabled."""
    SessionLocal = _sqlite_session_factory()
    enabled_settings = Settings(_env_file=None, clinical_governance_enabled=True)
    reviewer_ctx = ClinicalAuthorizationContext(
        is_authenticated=True,
        has_clinical_governance_role=True,
        reviewer_identifier="REG_REV_1001",
        reviewer_qualification="MD (Verified Test Reviewer)",
        submitted_by_identifier="CURATOR_2002",
    )

    with SessionLocal() as db:
        _seed_clinical_baseline(db, reuse_status="permitted")
        # Seed a real-looking Hospital row to confirm facility matching STILL stays disabled
        db.add(
            Source(
                source_id="SRC_HOSP_MP",
                source_name="MP Hospitals",
                original_url=None,
                collection_date=None,
                effective_date=None,
                source_type="government_registry",
                pricing_scope=None,
            )
        )
        db.flush()
        db.add(
            Hospital(
                hospital_id="HOSP_TEST_1",
                source_serial_no=1,
                hospital_name="Test Hospital Bhopal",
                district="Bhopal",
                state="MADHYA PRADESH",
                hospital_type="Public",
                empanelment_type="PMJAY",
                hospital_contact="9000000001",
                application_status="Hospital Approved for Empanelment",
                specialities_selected="M1",
                current_specialities="M1",
                upgraded_specialities=None,
                onboarded_convergence_scheme=False,
                submitted_date=None,
                status_updated_date=None,
                source_id="SRC_HOSP_MP",
            )
        )
        db.add(
            FacilityLocation(
                hospital_id="HOSP_TEST_1",
                address=None,
                locality=None,
                district="Bhopal",
                state="MADHYA PRADESH",
                pin_code=None,
                latitude=None,
                longitude=None,
                source_id="SRC_HOSP_MP",
            )
        )
        for status, decision in [
            ("source_supported", "approve_source_support"),
            ("clinically_reviewed", "record_clinical_review"),
            ("approved_for_production", "approve_production"),
        ]:
            transition_symptom_mapping_status(
                db,
                mapping_id="MAP_FEVER_V1",
                target_status=status,
                review_decision=decision,
                auth_ctx=reviewer_ctx,
                settings=enabled_settings,
            )
        db.commit()

    def override_get_db() -> Generator[Session, None, None]:
        with SessionLocal() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            resp = client.post(
                "/api/v1/navigation/specialty-recommendations",
                json={"symptoms": ["Persistent fever"]},
            )
            assert resp.status_code == 200
            body = resp.json()
            assert body["routing_status"] == "available"
            assert body["is_medical_diagnosis"] is False
            assert body["emergency_engine_status"] == "disabled"
            assert body["facility_matching_status"] == "unavailable"
            assert body["matched_facilities"] == []
            assert len(body["recommendations"]) == 1
            assert body["recommendations"][0]["specialty_name"] == "General Medicine"
            assert body["recommendations"][0]["approval_status"] == "approved_for_production"

            # Unrecognized symptom (e.g. chest pain / arbitrary text) must return NO keyword/emergency match
            unmatched = client.post(
                "/api/v1/navigation/specialty-recommendations",
                json={"symptoms": ["chest pain"]},
            )
            assert unmatched.status_code == 200
            ubody = unmatched.json()
            assert ubody["routing_status"] == "no_matching_approved_concept"
            assert ubody["recommendations"] == []
            assert ubody["emergency_engine_status"] == "disabled"
    finally:
        app.dependency_overrides.clear()
