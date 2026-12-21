# AROGYAONE — PHASE 6: PRE-IMPLEMENTATION AUDIT

**Date:** 2026-12-21  
**Project Root:** `D:\PROGRAMING FILE\Arogyaone`  
**Active Alembic Revision:** `1160783d8305` (`add_pg_trgm_search_indexes`)  
**Audit Scope:** Existing Phase 1–5 backend, all 10 PostgreSQL tables, pricing classifications, facility/professional limitations, and design of Cost Estimation & Facility Comparison APIs.

---

## 1. Existing System & Schema Inspection

- **Backend & Conventions:** FastAPI `0.168.3` with synchronous `def` routes and synchronous SQLAlchemy `2.1.10` (`psycopg` v3), `pydantic` `2.14.4`, centralized `AppException` (`400 BAD_REQUEST`, `404 RESOURCE_NOT_FOUND`), `RequestValidationError` (`422 VALIDATION_ERROR`), `SQLAlchemyError` (`503 DATABASE_UNAVAILABLE`), and `X-Request-ID` tracing.
- **Database Schema (10 Tables, 5,254 Reconciled Records):**
  - `sources` (`5`): Provenance metadata (`SRC_HOSP_MP`, `SRC_DOC_ABDM`, `SRC_DIAG_LIST`, `SRC_CGHS_BPL`, `SRC_PMBI_MRP`).
  - `hospitals` (`233`) & `facility_locations` (`233`, 1:1 via `hospital_id`).
  - `doctors` (`156`) & `doctor_hospital_affiliations` (`0`).
  - `accreditations` (`0`).
  - `medical_services` (`159`) & `diagnostic_prices` (`159`, 1:1 via `service_id`).
  - `procedure_prices` (`1,856`).
  - `medicine_prices` (`2,453`).
- **Migration Necessity Check:** Neither `POST /api/v1/cost-estimates` nor `POST /api/v1/comparisons/facilities` requires persistent storage or new columns/indexes; all lookups resolve directly against existing PKs (`diagnostic_id`, `procedure_id`, `drug_code`, `hospital_id`). **Zero Alembic migrations required for Phase 6.**

---

## 2. Explicit Dataset Limitations Documented

### 2.1 Facilities (`hospitals` & `facility_locations`)
- **`233` facilities** exist across **`22` Madhya Pradesh districts**.
- **Only `14` facilities** are listed in `Bhopal` (all `Public`, `PMJAY`).
- Facility `address`, `locality`, `pin_code`, `latitude`, and `longitude` are **`100% NULL`** (`0/233` with coordinates).
- **Hospital-specific services and hospital-specific prices are unavailable** (no FK connects `hospitals` to `medical_services`, `diagnostic_prices`, `procedure_prices`, or `medicine_prices`).
- **`doctor_hospital_affiliations` has `0` records** (no verified doctor-hospital links).
- **`accreditations` has `0` records** (no verified NABH/NABL accreditation records; PM-JAY/CGHS empanelment does not imply NABH accreditation).

### 2.2 Diagnostic Prices (`diagnostic_prices` + `medical_services`)
- **`159` diagnostic catalog records** exist (`94` Laboratory, `65` Radiology).
- **`1` record (`DIAG_0042`, `VITAMIN D`) has `price = NULL`** (`is_price_missing = True`, `remarks = 'Charge not listed in source data'`).
- All prices carry `price_type = 'reference_standard_rate'` — general reference rates, **not hospital-specific quotations**.

### 2.3 Procedure Prices (`procedure_prices`)
- **`1,856` CGHS Bhopal procedure records** exist (`reference_classification = 'cghs_reference_rate'`, `SRC_CGHS_BPL`, effective `2024-02-01`).
- Separate **`non_nabh_rate`** and **`nabh_rate`** columns exist (`NUMERIC(12,2)`).
- **`28` records (`is_deleted_or_cross_ref = True`) have `NULL` rates** and must remain excluded by default (returning unavailable/excluded notice if explicitly requested by ID).
- Duplicate procedure names across distinct CGHS sections (`Serum Iron`: `CGHS_1457` vs `CGHS_1515`) must remain separate by `procedure_id`.
- CGHS Bhopal reference rates must **never** be presented as actual hospital billing prices, and selecting a CGHS NABH rate does **not** establish that any hospital is NABH accredited.

### 2.4 Medicine Prices (`medicine_prices`)
- **`2,453` PMBI generic medicine records** exist (`price_classification = 'pmbi_reference_mrp'`, `SRC_PMBI_MRP`).
- **`353` records have `mrp = 0.00` and `is_zero_mrp = True`** (e.g., `drug_code = 701`). Zero MRP indicates MRP not published in source and must **never** be presented as a free medicine (`₹0`).
- PMBI prices are source-listed reference MRPs, **not** guaranteed retail pharmacy selling prices.
- `unit_size` (pack size, e.g., `"10's"`, `"10 ml Vial"`) must be preserved; `quantity` represents pack/unit count, never clinical dosage or regimen duration.

---

## 3. Design Decisions for Phase 6

1. **Separated Subtotals & `patient_payable_total: null`:** Because diagnostic reference rates (`SRC_DIAG_LIST`), CGHS Bhopal rates (`SRC_CGHS_BPL`, NABH vs Non-NABH), and PMBI generic MRPs (`SRC_PMBI_MRP`) belong to distinct pricing frameworks and are not hospital-specific bills, `POST /api/v1/cost-estimates` will return **four separate subtotals** (`diagnostics_reference_subtotal`, `procedures_non_nabh_reference_subtotal`, `procedures_nabh_reference_subtotal`, `medicines_mrp_reference_subtotal`) and explicitly return `patient_payable_total: null` with a clear `patient_payable_unavailable_reason` explanation.
2. **Exact `Decimal` Arithmetic:** All monetary computations use Python `Decimal` quantized to `Decimal("0.01")` with `ROUND_HALF_UP`, recomputing every price strictly from PostgreSQL (never trusting client prices/totals).
3. **Evidence-Based Facility Comparison:** `POST /api/v1/comparisons/facilities` compares `2` to `5` unique valid `hospital_id`s on verified fields only (including specialty code overlap/differences and upgrade flags), explicitly returning `unavailable_comparison_fields` and zero price/quality/rating rankings.
