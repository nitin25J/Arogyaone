# AROGYAONE — PHASE 7B: CLINICAL NAVIGATION INFRASTRUCTURE IMPLEMENTATION PLAN

**Date:** 2026-12-21  
**Project Root:** `D:\PROGRAMING FILE\Arogyaone`  
**Baseline:** Phases 0–6 complete + Phase 7A clinical readiness audit + Phase 7A.1 remediation (`abe17b40e99d`)  
**Scope:** Infrastructure only — normalized PostgreSQL schema, Alembic migration, strict lifecycle/governance engine, fail-closed `POST /api/v1/navigation/specialty-recommendations` endpoint, OpenAPI/API contract docs, and isolated automated + live read-only verification.

---

## 1. Pre-Implementation Findings

- **Live Schema State:** Alembic revision `abe17b40e99d (head)` with 10 populated/structured tables (`5,254` dataset rows, `sources.pricing_scope` backfilled for verified tariff/MRP sources, RLS enabled across all 10 tables).
- **Auth State:** No external user or administrator authentication provider (`JWT` / Supabase Auth / admin RBAC) is configured yet (`exceptions.py` defines generic `401`/`403` error codes only). Therefore, per Phase 7B security rules, clinical management mutation routes will **not** be exposed publicly and governance mutations remain disabled unless an authenticated, authorized server context is explicitly provided.
- **Clinical Data Readiness:** Zero verified symptom-to-specialty mappings, zero emergency red-flag rules, zero verified NHA AB PM-JAY specialty-code definitions, and zero hospital service availability records exist. All 7 new tables must be created empty without inventing placeholder rows.

---

## 2. Database Schema Architecture (7 Normalized Tables)

All 7 tables inherit `app.db.base.Base` (`NAMING_CONVENTION`), use `RESTRICT` foreign keys to protect historical provenance, enforce lifecycle/date/version `CHECK` constraints at PostgreSQL level, and enable Row Level Security (`REVOKE ALL` from `PUBLIC`, `anon`, `authenticated`).

1. **`clinical_sources`** — Authoritative clinical guideline & license provenance (`clinical_source_id`, `source_title`, `issuing_organization`, `source_url`, `publication_date`, `revision_date`, `geographic_applicability`, `intended_population`, `clinical_scope`, `license_type`, `reuse_permission_status`, `source_verification_status`, `created_at`, `updated_at`).
2. **`canonical_specialties`** — NMC/authoritative broad specialties (`specialty_id`, `canonical_name` [unique], `authoritative_source_id` FK -> `clinical_sources`, `authoritative_source_reference`, `specialty_status`, `created_at`, `updated_at`).
3. **`symptom_concepts`** — Controlled citizen/clinical symptom concepts (`symptom_id`, `canonical_term`, `description`, `terminology_system`, `terminology_code`, `language`, `source_id` FK -> `clinical_sources`, `verification_status`, `created_at`, `updated_at`, unique `(canonical_term, language)`).
4. **`symptom_specialty_mappings`** — Versioned, evidence-backed symptom-to-specialty links (`mapping_id`, `symptom_id` FK, `specialty_id` FK, `source_id` FK, `source_document_version`, `evidence_locator`, `evidence_reference`, `evidence_reuse_status`, `clinical_review_status`, `approval_status`, `mapping_version`, `effective_from`, `effective_until`, `created_at`, `updated_at`, unique `(symptom_id, specialty_id, mapping_version)`).
5. **`emergency_red_flag_rules`** — Evidence-backed escalation rules (`rule_id`, `rule_identifier` [unique], `rule_description`, `source_id` FK, `source_document_version`, `evidence_locator`, `clinical_review_status`, `approval_status`, `effective_from`, `effective_until`, `created_at`, `updated_at`).
6. **`clinical_review_audit_log`** — Immutable append-only review trail (`review_id`, `entity_type`, `entity_id`, `reviewer_identifier`, `reviewer_qualification`, `verification_status`, `review_decision`, `review_notes`, `reviewed_at`).
7. **`facility_specialty_code_dictionary`** — Strict separation of raw facility codes (`AB_PMJAY_HBP`, etc.) from clinical mappings (`dictionary_id`, `source_system`, `original_specialty_code`, `canonical_specialty_id` nullable FK -> `canonical_specialties`, `source_id` FK -> `clinical_sources`, `evidence_reference`, `verification_status`, `approval_status`, `created_at`, `updated_at`, unique `(source_system, original_specialty_code)`).

---

## 3. Approval Lifecycle & Governance Controls

- Allowed lifecycle states:
  `unverified_pending_review` -> `source_supported` -> `clinically_reviewed` -> `approved_for_production` -> `deprecated_superseded`
- Database `CHECK` constraints + service-layer guards enforce:
  - Production approval (`approved_for_production`) requires `clinical_review_status` in `('clinically_reviewed', 'approved_for_production')`, documented `reuse_permission_status = 'permitted'`, verified `clinical_sources`, non-empty evidence references, and a recorded `ClinicalReviewAuditLog` row.
  - Modifying an already `approved_for_production` mapping cannot happen in place — it requires creating a new `mapping_version` starting in `unverified_pending_review` / fresh review.
  - `clinical_review_audit_log` rows are strictly append-only.
  - Public API endpoints cannot approve, mutate, or promote clinical entities.

---

## 4. Navigation Endpoint & Emergency Boundary

- **Endpoint:** `POST /api/v1/navigation/specialty-recommendations`
- **Request schema (`SpecialtyRecommendationRequest`, `extra="forbid"`):**
  - `symptoms`: list of `1..10` non-empty stripped strings (`3..200` chars each)
  - `language`: optional ISO language tag (`max_length=16`)
  - `population_context`: optional `Literal["adult", "pediatric", "maternal", "elderly", "unspecified"]`
- **Fail-closed Behavior:**
  - Checks PostgreSQL for active `approved_for_production` mappings with verified source, permitted reuse, active date window, and audit log backing.
  - Until approved evidence exists, raises HTTP `503` with `error.code = "CLINICAL_ROUTING_NOT_CONFIGURED"` and `details.routing_status = "unavailable"`, returning zero clinical recommendations.
  - Zero keyword, heuristic, or LLM fallback routing.
  - Emergency classification engine remains strictly disabled (`emergency_engine_status = "disabled"`).
  - Facility matching remains unavailable (`facility_matching_status = "unavailable"`).
  - Raw symptom strings are never logged.

---

## 5. Verification Plan

- Add models (`app/models/`), Alembic migration, governance service (`app/services/clinical_governance_service.py`), navigation service & endpoint (`app/services/navigation_service.py`, `app/api/v1/endpoints/navigation.py`), schemas (`app/schemas/navigation.py`).
- Test schema/FK/constraints/Alembic head/downgrade, lifecycle transitions, audit immutability, versioning, unauthorized/disabled management guards, navigation validation + `503 CLINICAL_ROUTING_NOT_CONFIGURED`, isolated rejection of unverified/deprecated mappings, and disabled emergency/facility-matching boundaries.
- Run full Phase 1–7 regression tests (`pytest -v`), apply Alembic migration to Supabase, verify live schema (7 empty tables + existing 5,254 dataset rows intact) and live `503` response on `POST /api/v1/navigation/specialty-recommendations`, and generate `reports/phase_7/PHASE_7B_IMPLEMENTATION_REPORT.md`.
