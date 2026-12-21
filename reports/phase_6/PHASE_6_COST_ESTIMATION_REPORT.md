# AROGYAONE — PHASE 6: COST ESTIMATION & FACILITY COMPARISON REPORT

**Date:** 2026-12-21  
**Project Root:** `D:\PROGRAMING FILE\Arogyaone`  
**Runtime:** Python `3.13.15` (`backend/.venv`)  
**Active Alembic Revision:** `1160783d8305` (no schema changes required in Phase 6)  
**Phase Status:** **Complete (`POST /api/v1/cost-estimates` & `POST /api/v1/comparisons/facilities` live against Supabase PostgreSQL; `49/49` Pytest checks passed)**

---

## 1. Pre-Implementation Audit Summary

Documented in [PHASE_6_PRE_IMPLEMENTATION_AUDIT.md](PHASE_6_PRE_IMPLEMENTATION_AUDIT.md):
- Verified all 10 PostgreSQL tables (`5,254` records), pricing classifications, and Phase 4–5 conventions.
- Confirmed `233` facilities (`14` in Bhopal, `0` with coordinates/addresses), `0` doctor-hospital affiliations, `0` accreditations, `159` diagnostics (`DIAG_0042` missing price), `1,856` CGHS procedures (`28` deleted/cross-ref with NULL rates), and `2,453` PMBI medicines (`353` zero-MRP).
- Confirmed zero database migrations or additional packages were needed.

---

## 2. Files Created & Modified

- **Audit & Final Reports:**
  - `reports/phase_6/PHASE_6_PRE_IMPLEMENTATION_AUDIT.md`
  - `reports/phase_6/PHASE_6_COST_ESTIMATION_REPORT.md`
- **Schemas:**
  - `backend/app/schemas/cost_estimate.py`
  - `backend/app/schemas/comparison.py`
- **Services:**
  - `backend/app/services/cost_estimation_service.py`
  - `backend/app/services/comparison_service.py`
- **API Routers & Registration:**
  - `backend/app/api/v1/endpoints/cost_estimates.py`
  - `backend/app/api/v1/endpoints/comparisons.py`
  - `backend/app/api/v1/router.py`
- **Tests & Documentation:**
  - `backend/tests/test_cost_estimation.py`
  - `backend/tests/test_comparisons.py`
  - `documentation/API_CONTRACT_V1.md`

---

## 3. New Endpoint Behavior

### A. `POST /api/v1/cost-estimates`
- Accepts `1`–`50` requested items (`item_type`: `diagnostic | procedure | medicine`, `item_id`, positive `quantity <= 1000`, optional `procedure_rate_basis`: `nabh | non_nabh | both` for procedures only).
- Rejects client-supplied price/total fields via Pydantic `ConfigDict(extra="forbid")` (`422 VALIDATION_ERROR`).
- Batch-loads all requested IDs in at most 3 `IN (...)` queries; missing IDs raise `404 RESOURCE_NOT_FOUND` with `details.missing_items`.
- Keeps missing diagnostic prices (`DIAG_0042`), deleted/cross-ref CGHS rows (`CGHS_0384`), NULL procedure rates, and zero-MRP PMBI medicines (`is_zero_mrp=true`) excluded from totals with explicit `availability_status` and warnings.
- Returns `patient_payable_total: null` with `patient_payable_unavailable_reason`.

### B. `POST /api/v1/comparisons/facilities`
- Accepts `2`–`5` unique `hospital_id` strings (`<2` or `>5` -> `422`, duplicate IDs -> `400 BAD_REQUEST`, missing IDs -> `404 RESOURCE_NOT_FOUND` with `details.missing_hospital_ids`).
- Compares only verified PostgreSQL attributes (`hospital_name`, `district`, `state`, `hospital_type`, `empanelment_type`, `hospital_contact`, `application_status`, `current_specialities`, `upgraded_specialities`, dynamic `accreditations_count=0`, `linked_professionals_count=0`, `location` with NULL coordinates).
- Computes `shared_specialty_codes` and `unique_specialty_codes_by_hospital`, sets `ranking_applied: false`, and explicitly lists all `8` `unavailable_comparison_fields`.

---

## 4. Calculation Formulas & Rounding Policy

- **Arithmetic Type:** Python `decimal.Decimal` throughout (`quantize_inr()` -> `Decimal.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)`).
- **Formulas:**
  - Diagnostic line total: `quantize_inr(quantize_inr(diagnostic_prices.price) * quantity)` when `price IS NOT NULL AND is_price_missing = FALSE`.
  - CGHS Procedure scenario totals:
    - `non_nabh_line_total = quantize_inr(quantize_inr(non_nabh_rate) * quantity)` when `basis in ('non_nabh', 'both')` and active rate present.
    - `nabh_line_total = quantize_inr(quantize_inr(nabh_rate) * quantity)` when `basis in ('nabh', 'both')` and active rate present.
  - PMBI Medicine line total: `quantize_inr(quantize_inr(medicine_prices.mrp) * quantity)` when `is_zero_mrp = FALSE AND mrp > 0` (`quantity` = number of source `unit_size` packs/units).
- **Subtotal Isolation:** Four independent subtotals (`diagnostics_reference_total`, `procedures_non_nabh_reference_total`, `procedures_nabh_reference_total`, `medicines_mrp_reference_total`) are summed independently and never merged into a single patient bill.

---

## 5–6. Pricing-Source Classifications & Data Limitations

- **Diagnostics (`SRC_DIAG_LIST`):** `reference_standard_rate` (`Diagnostic Reference Standard Rate — Not a hospital quotation`).
- **Procedures (`SRC_CGHS_BPL`):** `cghs_reference_rate` (`CGHS Bhopal Reference Rate — Not hospital-specific billing`; NABH rate does not imply facility NABH accreditation).
- **Medicines (`SRC_PMBI_MRP`):** `pmbi_reference_mrp` (`PMBI Reference MRP (per source unit_size) — Not guaranteed pharmacy selling price`; zero MRP is never free).
- **Facility Comparison Gaps:** Hospital-specific prices, verified service catalogues, doctor affiliations, accreditation records, addresses/coordinates, and distances are unavailable and surfaced explicitly.

---

## 7. Representative Live Supabase Probes

Executed against live Supabase PostgreSQL (`TestClient(app)`):

1. **Mixed Cost Estimate (`POST /api/v1/cost-estimates` -> `200 OK`):**
   - Inputs: `DIAG_0001` (qty `2`), `DIAG_0042` (qty `1`), `CGHS_0003` (`both`, qty `1`), `CGHS_0384` (`non_nabh`, qty `1`), `drug_code=1` (qty `3`), `drug_code=701` (qty `1`).
   - Observed Subtotals:
     - `diagnostics_reference_total`: `100.0` (`1` calculable, `1` unavailable `missing_price` for `DIAG_0042`)
     - `procedures_non_nabh_reference_total`: `255.0` (`1` calculable)
     - `procedures_nabh_reference_total`: `300.0` (`1` calculable; `1` unavailable `excluded_deleted_or_cross_ref` for `CGHS_0384`)
     - `medicines_mrp_reference_total`: `30.96` (`10.32 * 3` for `drug_code=1`, `10's`; `1` unavailable `zero_mrp_not_published` for `drug_code=701`)
     - `patient_payable_total`: `null`
   - Sources returned: `SRC_DIAG_LIST`, `SRC_CGHS_BPL`, `SRC_PMBI_MRP`.
2. **Bhopal Facility Comparison (`POST /api/v1/comparisons/facilities` -> `200 OK`):**
   - Inputs: `["HOSP23G100126", "HOSP23G01396"]` (`AIIMS Bhopal` vs `HAMIDIA HOSPITAL`).
   - Result: `same_district: true`, `shared_specialty_codes`: `24` codes, `unique_specialty_codes_by_hospital`: `HOSP23G100126 -> ["BM", "ER", "ID", "IN", "OT", "TG"]`, `HOSP23G01396 -> []`, `ranking_applied: false`, `accreditations_available: false`, `affiliations_available: false`, `has_coordinates: false`.
3. **Invalid Hospital ID Comparison (`["HOSP23G100126", "HOSP_INVALID_999"]` -> `404 RESOURCE_NOT_FOUND`):**
   - Returned `details: {"missing_hospital_ids": ["HOSP_INVALID_999"]}`.
4. **OpenAPI Schema:** `21` total paths verified, including `/api/v1/cost-estimates` and `/api/v1/comparisons/facilities`.

---

## 8–9. Automated Test & Regression Results

Command executed in `backend/`:
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

- **Result:** **`49 passed, 1 warning in 5.17s`**
  - `tests/test_cost_estimation.py`: `6` passed (diagnostics valid/multiple/missing, CGHS non-NABH/NABH/both/missing/deleted, Decimal `ROUND_HALF_UP` & zero-MRP medicines, mixed categories + duplicate items + `patient_payable_total: null`, validation/404/client-price rejection, missing source metadata).
  - `tests/test_comparisons.py`: `3` passed (2-facility comparison & missing fields, 5-facility max & bounds, unknown 404 & duplicate 400).
  - Phase 1–5 regression (`test_health.py` `10`, `test_database.py` `6`, `test_models.py` `5`, `test_ingestion.py` `6`, `test_api_v1.py` `8`, `test_search.py` `5`): **`40/40` passed**.

---

## 10–12. Migrations, Limitations & Integrity Confirmation

- **Migrations:** None required (`1160783d8305` remains head).
- **Known Limitations:** Cost estimation reflects reference tariffs rather than hospital retail quotes; facility comparison lacks facility-level prices, verified service menus, doctor rosters, accreditations, and coordinates.
- **Explicit Integrity Confirmation:** Zero records were fabricated, zero hospital-specific price claims were introduced, zero test rows were written to Supabase, and all `5,254` dataset records plus `Dataset/Arogyaone_Final_Dataset.zip` remain unmodified.
