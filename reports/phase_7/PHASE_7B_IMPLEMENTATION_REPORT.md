# AROGYAONE — PHASE 7B: CLINICAL NAVIGATION INFRASTRUCTURE IMPLEMENTATION REPORT

**Date:** 2026-12-21  
**Project Root:** `D:\PROGRAMING FILE\Arogyaone`  
**Baseline:** Phases 0–6, Phase 7A Clinical Data Readiness Audit, and Phase 7A.1 Remediation (`abe17b40e99d`)  
**Status:** **COMPLETE (Infrastructure Ready — Clinical Routing Fail-Closed `503`, Emergency Engine Disabled, Zero Fabricated Data)**

---

## 1. Seven Normalized Database Models

Implemented in `backend/app/models/` inheriting `Base` (`NAMING_CONVENTION`), sharing `ClinicalTimestampMixin` (`created_at`, `updated_at`) and lifecycle constants from `backend/app/models/clinical_base.py`, exported via `backend/app/models/__init__.py`:

| # | Model & File | Table Name | Primary Key & Key Constraints |
| :-: | :--- | :--- | :--- |
| 1 | `ClinicalSource` (`clinical_source.py`) | `clinical_sources` | `clinical_source_id`; checks on `reuse_permission_status`, `source_verification_status`, `revision_date >= publication_date` |
| 2 | `CanonicalSpecialty` (`canonical_specialty.py`) | `canonical_specialties` | `specialty_id`; unique `canonical_name`; FK `authoritative_source_id -> clinical_sources.clinical_source_id` (`RESTRICT`); `specialty_status` lifecycle check |
| 3 | `SymptomConcept` (`symptom_concept.py`) | `symptom_concepts` | `symptom_id`; unique `(canonical_term, language)`; FK `source_id -> clinical_sources.clinical_source_id` (`RESTRICT`); `verification_status` lifecycle check |
| 4 | `SymptomSpecialtyMapping` (`symptom_specialty_mapping.py`) | `symptom_specialty_mappings` | `mapping_id`; FKs to `symptom_concepts`, `canonical_specialties`, `clinical_sources` (`RESTRICT`); unique `(symptom_id, specialty_id, mapping_version)`; positive version; date window; DB check blocking `approved_for_production` unless `evidence_reuse_status = 'permitted'` and clinically reviewed |
| 5 | `EmergencyRedFlagRule` (`emergency_red_flag_rule.py`) | `emergency_red_flag_rules` | `rule_id`; unique `rule_identifier`; FK `source_id -> clinical_sources.clinical_source_id` (`RESTRICT`); date window; DB check requiring clinical review before `approved_for_production` |
| 6 | `ClinicalReviewAuditLog` (`clinical_review_audit_log.py`) | `clinical_review_audit_log` | `review_id`; append-only review trail indexed on `(entity_type, entity_id, reviewed_at)` with `entity_type`, `verification_status`, and `review_decision` checks |
| 7 | `FacilitySpecialtyCodeDictionary` (`facility_specialty_code_dictionary.py`) | `facility_specialty_code_dictionary` | `dictionary_id`; unique `(source_system, original_specialty_code)`; nullable FK `canonical_specialty_id -> canonical_specialties.specialty_id` (`RESTRICT`); FK `source_id -> clinical_sources.clinical_source_id` (`RESTRICT`); DB check requiring verified/reviewed status and non-null `canonical_specialty_id` before production approval |

None of the 53 existing opaque hospital specialty codes (`M1`, `S1`, etc.) were mapped without authoritative NHA HBP evidence.

---

## 2. Alembic Migration Details

- **Revision:** `ce1c86df94c5_add_clinical_navigation_tables.py` (`down_revision = 'abe17b40e99d'`)
- **Upgrade:** Creates all 7 tables, check constraints, unique constraints, `RESTRICT` foreign keys, and B-tree indexes with zero synthetic `INSERT` rows. Enables PostgreSQL Row Level Security (`ENABLE ROW LEVEL SECURITY`) and executes `REVOKE ALL` from `PUBLIC`, `anon`, and `authenticated` across all 7 tables.
- **Downgrade:** Cleanly drops all indexes and all 7 clinical tables back to revision `abe17b40e99d`. Verified via offline SQL (`alembic upgrade abe17b40e99d:ce1c86df94c5 --sql` and `alembic downgrade ce1c86df94c5:abe17b40e99d --sql`) and applied live to Supabase PostgreSQL.

---

## 3. Clinical Approval Lifecycle

Enforced at both PostgreSQL constraint level and in `backend/app/services/clinical_governance_service.py`:
- **States:** `unverified_pending_review` -> `source_supported` -> `clinically_reviewed` -> `approved_for_production` -> `deprecated_superseded`
- **Rules enforced:**
  1. Direct jumps from `unverified_pending_review` to `approved_for_production` are rejected (`409 INVALID_LIFECYCLE_TRANSITION`).
  2. Production approval requires `source_verification_status == 'verified'`, documented `reuse_permission_status == 'permitted'`, non-empty `evidence_locator`/`evidence_reference`, and a prior recorded clinical review in `clinical_review_audit_log`.
  3. Modifying an approved mapping requires `create_new_mapping_version()`, creating `mapping_version + 1` in `unverified_pending_review` requiring a fresh review.
  4. `deprecated_superseded` is terminal and excluded from navigation queries.
  5. `clinical_review_audit_log` is append-only (`update_review_audit_log_forbidden()` raises `409 IMMUTABLE_AUDIT_LOG`).

---

## 4. Source Provenance Design

- All specialties, symptoms, mappings, emergency rules, and facility specialty dictionary records tie via `RESTRICT` foreign keys to `clinical_sources`.
- `ClinicalSource` separates bibliographic provenance (`source_title`, `issuing_organization`, `source_url`, `publication_date`, `revision_date`) from licensing/reuse clearance (`license_type`, `reuse_permission_status`) and verification status (`source_verification_status`).
- Restricted sources (such as `restricted_permission_required`) can be tracked structurally without copying restricted clinical text or allowing `approved_for_production` promotion.

---

## 5. Authorization and Security

- `Settings.clinical_governance_enabled` in `backend/app/core/config.py` defaults strictly to `False` because no user/admin authentication provider is yet configured.
- No public clinical mutation or approval endpoints are exposed on `api_router`; no public request can self-approve or alter clinical rows.
- `require_clinical_governance_authorization()` enforces fail-closed guards:
  - `403 CLINICAL_GOVERNANCE_DISABLED` when `clinical_governance_enabled` is `False`
  - `401 UNAUTHORIZED` when unauthenticated
  - `403 FORBIDDEN` when caller lacks governance role or qualified clinical credentials
  - `403 SELF_APPROVAL_FORBIDDEN` when `submitted_by_identifier == reviewer_identifier`
- Raw symptom text submitted to `/api/v1/navigation/specialty-recommendations` is never logged.

---

## 6. Navigation API Contract

Implemented `POST /api/v1/navigation/specialty-recommendations` in `backend/app/api/v1/endpoints/navigation.py`, `backend/app/schemas/navigation.py`, and `backend/app/services/navigation_service.py` (registered in `api_router` under tag `Clinical Navigation` and documented in OpenAPI + `documentation/API_CONTRACT_V1.md`):
- **Request (`SpecialtyRecommendationRequest`, `extra="forbid"`):**
  - `symptoms`: `list[str]` (`1..10` items; each stripped, deduplicated, `2..200` chars)
  - `language`: `str` (`2..16` chars, alphabetic/hyphenated, default `"en"`)
  - `population_context`: `Literal["adult", "pediatric", "maternal", "elderly", "unspecified"]` (default `"unspecified"`)
- **Active Query Gate:** Only matches rows satisfying all approval, review audit-log existence, source verification, reuse permission, and active effective-date window criteria.

---

## 7. Actual Routing Availability Status

**`routing_status: unavailable` (`503 CLINICAL_ROUTING_NOT_CONFIGURED`)**

With `0` approved clinical mappings in PostgreSQL, every valid request to `POST /api/v1/navigation/specialty-recommendations` returns HTTP `503`:
```json
{
  "error": {
    "code": "CLINICAL_ROUTING_NOT_CONFIGURED",
    "message": "Clinical specialty navigation is currently unavailable because no production-approved symptom-to-specialty mappings exist in PostgreSQL.",
    "details": {
      "routing_status": "unavailable",
      "emergency_engine_status": "disabled",
      "facility_matching_status": "unavailable",
      "recommendations": []
    },
    "request_id": "req_..."
  }
}
```
No keyword matching, heuristic rules, or LLM fallback routing exist.

---

## 8. Emergency Engine & Facility Matching Status

- **Emergency Engine:** `emergency_engine_status: "disabled"`. `emergency_red_flag_rules` contains `0` rows; no symptom is classified as emergency or non-emergency, no severity score is calculated, no treatment/dosage instructions are given, and no emergency phone numbers are fabricated.
- **Facility Matching:** `facility_matching_status: "unavailable"`, `matched_facilities: []`. Facilities are never matched via opaque codes, doctor registry categories, diagnostic lists, or CGHS tariffs.

---

## 9. Automated & Regression Test Results

Executed `pytest -v` in `backend/` across all Phase 1–7 test modules:
- `tests/test_api_v1.py`: 9 passed
- `tests/test_clinical_navigation.py`: 6 passed *(models/constraints/dictionary separation, Alembic upgrade & downgrade SQL, governance disabled & unauthorized/self-approval guards, lifecycle transitions + restricted reuse block + immutable audit history + versioning, navigation `503` + validation, isolated approved mapping keeping emergency & facility matching disabled)*
- `tests/test_comparisons.py`: 3 passed
- `tests/test_cost_estimation.py`: 7 passed
- `tests/test_database.py`: 7 passed
- `tests/test_health.py`: 10 passed
- `tests/test_ingestion.py`: 7 passed
- `tests/test_models.py`: 5 passed *(updated for 17 registered tables and head `ce1c86df94c5`)*
- `tests/test_search.py`: 5 passed
- **Total:** **`59 passed, 1 warning`** in `8.43s` (`StarletteDeprecationWarning` on `httpx`/`starlette.testclient`). Zero synthetic records were inserted into production Supabase.

---

## 10. Live Database & API Verification

Verified read-only against live Supabase PostgreSQL (`ce1c86df94c5`):
- **Alembic Version:** `ce1c86df94c5`
- **All 7 New Clinical Tables Created & Empty (`0` rows each):**
  `clinical_sources: 0`, `canonical_specialties: 0`, `symptom_concepts: 0`, `symptom_specialty_mappings: 0`, `emergency_red_flag_rules: 0`, `clinical_review_audit_log: 0`, `facility_specialty_code_dictionary: 0`.
- **Existing Dataset Integrity Unchanged:** `5,254` total dataset rows preserved across the original 10 tables.
- **Row Level Security:** `rowsecurity = true` confirmed across all 17 public data tables in `pg_tables`.
- **Live Navigation Probe:** `POST /api/v1/navigation/specialty-recommendations` returned HTTP `503` `CLINICAL_ROUTING_NOT_CONFIGURED` (`routing_status: "unavailable"`, `emergency_engine_status: "disabled"`, `facility_matching_status: "unavailable"`, `recommendations: []`), and `/api/v1/navigation/specialty-recommendations` appears in `/openapi.json`.

---

## 11. Remaining Clinical Prerequisites Before Enabling Routing

1. **Verified Authoritative Sources & Licensing Clearance:** Obtain written permission for ICMR STW content (if reproduced) and confirm WHO BEC/IITT licensing terms.
2. **Clinician-Reviewed & Approved Seed Data:** Populate `clinical_sources`, `canonical_specialties`, `symptom_concepts`, `symptom_specialty_mappings`, and `emergency_red_flag_rules` with qualified NMC-registered physician review recorded in `clinical_review_audit_log`.
3. **Authentication & RBAC Configuration:** Configure verified server-side reviewer authentication before enabling `clinical_governance_enabled`.
4. **Official AB PM-JAY Specialty Master & Verified Facility Services:** Required before decoding `facility_specialty_code_dictionary` or enabling facility matching.
