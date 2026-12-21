# AROGYAONE — PHASE 7A: CLINICAL DATA READINESS & SOURCE AUDIT

**Date:** 2026-12-21  
**Project Root:** `D:\PROGRAMING FILE\Arogyaone`  
**Audit Mode:** **Phase 7A — Audit Only** (Zero Python code changes, zero database changes, zero invented clinical mappings)  
**Overall Readiness Verdict:** **NO-GO for immediate symptom-to-specialty routing & facility matching** (Prerequisites & clinical governance required first)

---

## 1. Existing Database & Project Data Inventory (Actual Evidence)

Inspected read-only against live Supabase PostgreSQL (`17.12`, Alembic revision `1160783d8305`) and existing Phase 1–6 APIs:

### 1.1 Table Inventory (`5,254` Total Records)

| Table | Row Count | Clinical / Navigation Relevance |
| :--- | ---: | :--- |
| `sources` | `5` | Provenance metadata (`SRC_HOSP_MP`, `SRC_DOC_ABDM`, `SRC_DIAG_LIST`, `SRC_CGHS_BPL`, `SRC_PMBI_MRP`); all `original_url` values are `NULL`. |
| `hospitals` | `233` | MP empaneled facilities (`22` districts, `14` in Bhopal). Contains `53` distinct opaque specialty codes in `current_specialities` (`52` in `specialities_selected`, `35` in `upgraded_specialities`), with **no** code-to-name dictionary in the DB. |
| `facility_locations` | `233` | `district` and `state` (`MADHYA PRADESH`) only; `address`, `locality`, `pin_code`, `latitude`, and `longitude` are `100% NULL`. |
| `doctors` | `156` | ABDM Healthcare Professionals across `6` registry categories: `Doctor (Allopathic)` (`41`), `Nurse` (`33`), `AYUSH - Ayurvedic/Unani` (`28`), `Pharmacist` (`27`), `AYUSH - Homoeopathy` (`14`), `Dentist` (`13`). **No** clinical specialty column (e.g., Cardiology, Orthopaedics). |
| `doctor_hospital_affiliations` | `0` | Empty table — no verified link between professionals and hospitals. |
| `accreditations` | `0` | Empty table — no verified NABH/NABL accreditation records. |
| `medical_services` | `159` | Diagnostic test catalog (`94` Laboratory across `14` categories; `65` Radiology across `7` categories). Not a clinical outpatient/inpatient specialty catalog and not linked to `hospitals`. |
| `diagnostic_prices` | `159` | Reference standard diagnostic rates (`1:1` with `medical_services`; `DIAG_0042` has `price = NULL`). Not hospital-specific. |
| `procedure_prices` | `1,856` | CGHS Bhopal reference rates (`1,828` active + `28` deleted/cross-ref) across `64` sections. Reference tariffs, not hospital-specific service availability. |
| `medicine_prices` | `2,453` | PMBI generic medicine MRPs (`353` zero-MRP flagged). Not linked to hospitals or clinical indications. |

### 1.2 Opaque Hospital Specialty Codes Found in `hospitals.current_specialities` (`53` Codes)
`BM`, `CP`, `ER`, `ID`, `IN`, `M1`, `M2`, `M3`, `M4`, `M5`, `M6`, `M7`, `M8`, `MC`, `MG`, `MM`, `MN`, `MO`, `MP`, `MR`, `NA`, `OC`, `OT`, `S1`, `S2`, `S3`, `S4`, `S5`, `S6`, `S7`, `S8`, `S9`, `S10`, `S11`, `S12`, `S13`, `S14`, `S15`, `S16`, `SB`, `SC`, `SE`, `SG`, `SL`, `SM`, `SN`, `SO`, `SP`, `SS`, `ST`, `SU`, `SV`, `TG`.

### 1.3 Existing API Coverage
Phases 4–6 expose `GET /api/v1/{facilities,professionals,services,diagnostic-prices,procedure-prices,medicines,sources,meta/summary,search/suggestions}` and `POST /api/v1/{cost-estimates,comparisons/facilities}`. None implement symptom analysis, clinical specialty routing, or emergency triage.

---

## 2. Confirmed Clinical Data Gaps

1. **No symptom-to-specialty mapping table** exists anywhere in the database or dataset archive.
2. **Opaque hospital specialty codes (`M1`–`S16`, `ER`, etc.)** have no verified label/mapping table in the database.
3. **`medical_services` is diagnostic-only** (`Laboratory` and `Radiology` test lists), not a clinical specialty directory.
4. **Doctors are unlinked from hospitals** (`doctor_hospital_affiliations = 0`).
5. **Professional categories are not clinical specialties** (`Doctor (Allopathic)`, `Nurse`, `Pharmacist`, `Dentist`, `AYUSH`).
6. **Hospital-specific service availability is unestablished** (`hospitals` has no FK to `medical_services` or `procedure_prices`).
7. **Hospital street addresses and coordinates are unavailable** (`0/233` populated).
8. **Reference prices do not establish service availability** at any specific hospital.

---

## 3–5. Candidate Authoritative Clinical Sources, Applicability & Licensing

Every candidate source was checked via web search and live HTTP verification (`httpx`, 2026-12-21):

| # | Source Title & Issuing Body | Direct URL & Live HTTP Check | Publication / Revision Date | Geographic & Population Scope | Supports Mapping / Emergency? | Licensing & Reuse Restrictions | Clinician Review Required? |
| :-: | :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| 1 | **Standard Treatment Workflows (STWs)** — Indian Council of Medical Research (ICMR) & Dept. of Health Research (DHR), MoHFW | `https://stw.icmr.org.in` (**HTTP `200`**)<br>`https://www.icmr.gov.in` (**HTTP `200`**) | Vol. 1 (`2019`), Vol. 2 & Vol. 3 (`2022`), ongoing expansions | India (primary, secondary, tertiary tiers); adults & pediatrics | **Both** (broad medical/surgical specialty workflows + acute modules e.g. trauma, snakebite) | **All rights reserved (© ICMR/DHR).** Reproduction, storage, or transmission requires prior explicit written permission; advisory only, no indemnity. | **Yes** (mandatory) |
| 2 | **Standard Treatment Guidelines (STGs)** — MoHFW / National Health Mission (NHM) via National Health Systems Resource Centre (NHSRC QPS) | `https://qps.nhsrcindia.org/standard-treatment-guidelines` (**HTTP `200`**)<br>`https://nhm.gov.in` (**HTTP `200`**)<br>`https://www.mohfw.gov.in` (**HTTP `200`**) | Framework initiated `2015–2016`; ongoing module releases | India (public & private health institutions); adults & children | **Both** (condition-oriented guidance + Major Trauma & Snakebite STGs) | Government of India public guidelines; must verify per-document reproduction terms before verbatim embedding. | **Yes** (mandatory) |
| 3 | **WHO–ICRC Basic Emergency Care (BEC): Approach to the Acutely Ill and Injured** — WHO, ICRC, IFEM | `https://www.who.int/publications/i/item/9789241513081` (**HTTP `200`**) | October `2018` | Global (resource-limited emergency care); adults & children | **Emergency recognition** (ABCDE red flags: airway, breathing, shock, altered mental status, trauma) | **`CC BY-NC-SA 3.0 IGO`** (Non-Commercial, ShareAlike — commercial deployment requires separate WHO permission). | **Yes** (designed for frontline clinicians, must be adapted safely for patients) |
| 4 | **Interagency Integrated Triage Tool (IITT) / WHO Emergency Care Toolkit** — WHO, ICRC, MSF | `https://www.who.int/teams/integrated-health-services/clinical-services-and-systems/emergency-care` (**HTTP `200`**) | Developed starting `2019` | Global (emergency units); separate Red/Yellow/Green criteria for `>=12` yrs and `<12` yrs | **Emergency recognition** (acuity red flags & high-risk vital signs) | **`CC BY-NC-SA 3.0 IGO`** (Non-Commercial, ShareAlike; facility triage tool, not unsupervised patient self-triage). | **Yes** (mandatory) |
| 5 | **Recognized Broad Specialties (MD/MS Regulations)** — National Medical Commission (NMC) | `https://www.nmc.org.in/` (**HTTP `200`**) | Statutory postgraduate specialty regulations | India; canonical medical & surgical specialty taxonomy | **Canonical specialty taxonomy only** (not symptom rules) | Official Indian statutory registry reference. | **Yes** (for citizen-facing labels) |
| 6 | **Indian Public Health Standards (IPHS) 2022** — MoHFW / NHSRC | `https://nhsrcindia.org/iphs-2022-guidelines` (**UNAVAILABLE — TLS Handshake `ConnectTimeout`**) | `2022` (unverified directly) | India (DH, SDH, CHC, PHC facility capability norms) | Facility tier norm context (not symptom mapping) | Marked **unavailable** for direct ingestion until source PDFs are directly retrieved and verified. | **Yes** |
| 7 | **AB PM-JAY Health Benefit Package (HBP) Specialty Master** — National Health Authority (NHA) | `https://pmjay.gov.in` (**UNAVAILABLE — `ConnectTimeout`**) | Unverified directly in live check | India (PM-JAY empaneled hospitals) | Required to decode all `53` hospital specialty codes | Marked **unavailable** until official NHA HBP master spreadsheet/PDF is retrieved directly (secondary sources noted `M1`=General Medicine, `S1`=General Surgery, but full `53`-code mapping is unverified). | **Yes** |

---

## 6–8. Feasibility Analysis by Capability

### 6. Symptom-to-Specialty Mapping
- **Status:** **Not Ready (`0%` database coverage).**
- **Evidence Assessment:** Authoritative Indian sources (ICMR STWs, MoHFW/NHSRC STGs) and NMC's canonical specialty list *can* support broad, non-diagnostic specialty navigation (e.g., General Medicine, General Surgery, Orthopaedics, Ophthalmology, ENT, Dermatology, Obstetrics & Gynaecology, Paediatrics, Psychiatry, Emergency Medicine) **if and only if** a structured mapping table is curated with explicit source citations, ICMR reuse permission (if reproduced), and formal clinician sign-off.

### 7. Emergency Recognition & Escalation
- **Status:** **Clinically Supported in Literature, Governance-Gated for Citizen Use.**
- **Evidence Assessment:** WHO BEC (`2018`), WHO IITT (`2019+`), and NHSRC Major Trauma / Snakebite STGs define explicit emergency red flags (e.g., unresponsiveness, stridor, respiratory distress, severe acute chest/abdominal pain, heavy bleeding, active convulsions, altered mental status, snakebite, poisoning, severe pediatric dehydration/infants `<8` days).
- **Critical Constraints:**
  1. Emergency escalation **must** execute *before* and override routine specialty suggestions (directing immediate emergency assessment / calling `108` or `112`).
  2. Never compute invented numerical severity scores.
  3. Because WHO BEC/IITT are provider-facing tools under `CC BY-NC-SA 3.0 IGO`, citizen-facing phrasing requires clinician review and licensing alignment.

### 8. Facility Matching Feasibility
- **Status:** **UNAVAILABLE / BLOCKED (`NO-GO`).**
- **Reasons:**
  1. All `53` hospital specialty codes (`M1`–`S16`, `ER`, etc.) are unverified opaque tokens in the DB (`pmjay.gov.in` timed out; no official NHA HBP code table exists in DB).
  2. `medical_services` (`159` items) and `procedure_prices` (`1,856` items) have **zero** hospital foreign keys.
  3. `doctors` (`156` items) have **zero** hospital affiliations and **zero** specialty fields.
  4. `facility_locations` lacks street addresses and coordinates (`0/233`).
  - Therefore, matching a symptom recommendation to "Hospital X" in Bhopal or elsewhere in MP **must remain disabled** until an official PM-JAY specialty dictionary and/or verified facility service dataset is integrated.

---

## 9. Proposed Provenance-First Clinical Data Model (Design Only)

```mermaid
erDiagram
    clinical_sources ||--o{ symptom_specialty_mappings : "supports"
    clinical_sources ||--o{ emergency_red_flag_rules : "supports"
    clinical_sources ||--o{ facility_specialty_code_dictionary : "defines"
    symptom_concepts ||--o{ symptom_specialty_mappings : "maps"
    canonical_specialties ||--o{ symptom_specialty_mappings : "targets"
    canonical_specialties ||--o{ facility_specialty_code_dictionary : "aligns"
```

### Proposed Tables (Not Implemented in Phase 7A)
1. **`clinical_sources`**: `source_id` (PK), `title`, `issuing_organization`, `source_url`, `publication_date`, `revision_date`, `geographic_scope`, `intended_population`, `license_type`, `reuse_clearance_status`, `retrieved_at`.
2. **`canonical_specialties`**: `specialty_id` (PK, e.g., `SPEC_GEN_MED`), `nmc_specialty_name`, `clinical_domain`, `citizen_description`, `is_emergency_care` (`BOOLEAN`), `source_id` (FK).
3. **`symptom_concepts`**: `symptom_id` (PK), `canonical_label`, `search_synonyms` (`TEXT[]`), `age_applicability` (`all`, `adult`, `pediatric`), `pregnancy_flag` (`BOOLEAN`), `out_of_scope` (`BOOLEAN`).
4. **`symptom_specialty_mappings`**: `mapping_id` (PK), `symptom_id` (FK), `specialty_id` (FK), `source_id` (FK), `evidence_reference` (`TEXT` — exact section/page), `priority_rank` (`INTEGER`), **`review_status`** (`ENUM`: `source_supported`, `clinically_reviewed`, `approved_for_production`, `unverified_pending_review`, `deprecated_superseded`), `reviewed_by_name`, `reviewed_by_registration_no`, `reviewed_at`, `mapping_version`, `effective_from`, `effective_to`.
5. **`emergency_red_flag_rules`**: `rule_id` (PK), `red_flag_label`, `trigger_concepts` (`TEXT[]`), `age_bracket` (`all`, `adult_ge_12`, `child_lt_12`, `infant`), `escalation_message`, `emergency_numbers` (`108 / 112`), `source_id` (FK), `evidence_reference`, `review_status`, `rule_version`, `effective_from`.
6. **`clinical_review_audit_log`**: Immutable log of status transitions (`unverified_pending_review` -> `clinically_reviewed` -> `approved_for_production` / `deprecated_superseded`) with clinician registration ID and notes.
7. **`facility_specialty_code_dictionary`** *(strictly separate from symptom mappings)*: `specialty_code` (PK), `official_label`, `canonical_specialty_id` (FK nullable), `source_id` (FK), `verification_status`.

### Sample Evidence-Backed Mapping Schema Format *(Structural Template Only — Unverified Placeholder)*
```json
{
  "mapping_id": "TEMPLATE_MAP_000",
  "symptom_id": "SYM_TEMPLATE_EXAMPLE",
  "specialty_id": "SPEC_TEMPLATE_EXAMPLE",
  "source_id": "CLIN_SRC_WHO_IITT_2019",
  "evidence_reference": "Exact guideline chapter, table, and page number required here",
  "review_status": "unverified_pending_review",
  "reviewed_by_registration_no": null,
  "reviewed_at": null,
  "mapping_version": "0.1.0-draft",
  "effective_from": null
}
```

---

## 10. Proposed Future API Contract (Design Only — Not Implemented)

### `POST /api/v1/navigation/specialty-recommendations`

- **Request Model:**
  - `symptom_text`: `string` (`3 <= len <= 500`, optional if `symptom_ids` supplied)
  - `symptom_ids`: `list[str]` (optional, max `10`)
  - `age_group`: `Literal["adult_ge_12", "child_lt_12", "infant", "unspecified"] = "unspecified"`
  - `pregnancy_possible`: `bool | None = None`
  - `district`: `string | None = None` (used *only* if verified facility matching is unlocked in a future phase)
- **Mandatory Evaluation & Response Rules:**
  1. **Filter Gate:** Query **only** rules/mappings where `review_status = 'approved_for_production'`. Never return `unverified_pending_review` or `deprecated_superseded` mappings as approved guidance.
  2. **Emergency Precedence:** Evaluate `emergency_red_flag_rules` first. If triggered, return `emergency_escalation.triggered = true` with immediate `108 / 112` instruction and suppress routine outpatient routing.
  3. **Uncertainty & Out-of-Scope Handling:**
     - If `approved_for_production` mappings are absent, or symptom text is ambiguous/unrecognized/out-of-scope/multi-specialty, return explicit `navigation_status` (`"unavailable_pending_clinical_review"`, `"ambiguous_clarification_needed"`, `"unrecognized_symptom"`, `"out_of_scope"`) with `recommendations: []` and safe guidance to consult a qualified physician or nearest primary health center.
- **Proposed Response Envelope:**
  - `is_medical_diagnosis`: `false` (always)
  - `navigation_status`: `"approved_guidance" | "emergency_escalation" | "ambiguous_clarification_needed" | "unrecognized_symptom" | "unavailable_pending_clinical_review"`
  - `emergency_escalation`: `{ "triggered": bool, "message": str | null, "emergency_numbers": ["108", "112"], "source_citation": {...} | null }`
  - `recommendations`: list of `{ "specialty_id", "specialty_name", "clinical_review_status": "approved_for_production", "mapping_version", "source_citations": [...] }`
  - `facility_matching`: `{ "available": false, "reason": "Verified hospital specialty-code dictionary and facility service records are unavailable.", "matched_facilities": [] }`
  - `limitations_and_safety_notices`: list covering pediatric differences, multi-symptom uncertainty, and spelling/language limits.
  - `disclaimer`: `"Healthcare navigation support only. Does not provide medical diagnosis, prescriptions, dosages, or clinical treatment plans."`

---

## 11. Clinical Review Requirements

Before any mapping or emergency rule enters production (`approved_for_production`):
1. **Qualified Reviewer:** Registered medical practitioner under NMC (with verifiable registration number recorded in `clinical_review_audit_log`).
2. **Pediatric & Obstetric Sign-Off:** Explicit age-group boundaries (`<8` days, `<2` months, `<12` years, `>=12` years) and pregnancy red flags reviewed separately.
3. **Emergency Escalation Audit:** Verification that every red-flag rule prioritizes immediate emergency assessment (`108`/`112`) without false reassurance.
4. **Licensing Clearance:** Written permission for ICMR STW content (if stored/reproduced) and commercial-use clearance verification for WHO `CC BY-NC-SA 3.0 IGO` materials.

---

## 12. Security & Safety Risks

| Risk | Severity | Mitigation |
| :--- | :---: | :--- |
| **Unintended clinical diagnosis / prescribing** | Critical | Strictly deterministic, clinician-approved lookup rules only; zero free-form LLM diagnostic generation; mandatory non-diagnosis disclaimers. |
| **Missed emergency red flag (delaying care)** | Critical | Red-flag rule evaluation executes prior to specialty routing; always display emergency helpline banner (`108`/`112`) on acute/ambiguous inputs. |
| **Pediatric misrouting under adult rules** | High | Require age-group awareness; default to conservative escalation/pediatric caution when age is `unspecified`. |
| **False facility matching via opaque codes (`M1`, `S1`)** | High | Keep facility matching disabled (`available: false`) until official NHA HBP code definitions and facility service availability are verified. |
| **Copyright / Non-Commercial License Violation** | Medium | Do not copy ICMR STWs without permission or deploy WHO `CC BY-NC-SA 3.0 IGO` in commercial offerings without clearance. |

---

## 13. Missing Prerequisites for Phase 7B

1. **Official NHA AB PM-JAY HBP Specialty Code Master** retrieved directly from a verified government source (`pmjay.gov.in` / `nha.gov.in`) to decode all `53` hospital specialty codes.
2. **Clinician-Reviewed & Approved Seed Dataset** (`symptom_concepts`, `canonical_specialties`, `symptom_specialty_mappings`, `emergency_red_flag_rules`) with documented source citations and NMC-registered clinician sign-off.
3. **Licensing / Reuse Verification** for ICMR STWs and WHO BEC/IITT under Arogyaone's deployment model.
4. **Decision on Facility Matching Scope:** Either obtain verified hospital specialty/service data or explicitly keep facility matching disabled in Phase 7B.

---

## 14. GO / NO-GO Implementation Recommendation

**RECOMMENDATION: `NO-GO` FOR IMMEDIATE PHASE 7B IMPLEMENTATION.**

- **Why `NO-GO` now:** Arogyaone currently has **zero** verified symptom-to-specialty mappings, **zero** emergency red-flag rules, **unverified** opaque hospital specialty codes (`53` codes, with `pmjay.gov.in` unreachable during audit), **zero** doctor-hospital affiliations, and **no** clinician review sign-off. Implementing symptom routing or facility matching on current data would require fabricating clinical rules and guessing hospital capabilities.
- **Path to `GO`:** Once the missing prerequisites in Section 13 (clinician-approved source-backed mappings + licensing verification + optional NHA HBP master for facility matching) are supplied and approved, Phase 7B can safely implement the provenance-first schema and `POST /api/v1/navigation/specialty-recommendations` endpoint.
