# AROGYAONE — PHASE 7A.1: HARDCODING & DATA-PROVENANCE REMEDIATION REPORT

**Date:** 2026-12-21  
**Project Root:** `D:\PROGRAMING FILE\Arogyaone`  
**Scope:** Targeted remediation of all four findings (`MED-01`, `LOW-01`, `LOW-02`, `LOW-03`) from `reports/phase_7/AROGYAONE_HARDCODING_DATA_PROVENANCE_AUDIT.md`  
**Status:** **COMPLETE — All 4 audit findings resolved and verified against tests and live Supabase PostgreSQL (`abe17b40e99d`)**

---

## 1. Original Audit Findings & Corrections Implemented

| Finding ID | Severity | Original Issue | Remediation Implemented |
| :--- | :--- | :--- | :--- |
| **MED-01** | **MEDIUM** | Search thresholds (`MIN_FUZZY_QUERY_LENGTH=3`, `SIMILARITY_THRESHOLD=0.30`, `WORD_SIMILARITY_THRESHOLD=0.48` in `search_engine.py`), `MIN_SUGGESTION_QUERY_LEN=2` (`suggestions_service.py`), and `DEFAULT_DATASET_ZIP` (`dataset_ingestion.py`) were defined as scattered module constants outside `Settings`. | Added `search_min_fuzzy_query_length`, `search_similarity_threshold`, `search_word_similarity_threshold`, `suggestion_min_query_length`, and optional `dataset_zip_path` (+ `get_dataset_zip_path()`) to `Settings` in `backend/app/core/config.py`, documented them in `backend/.env.example`, and updated `search_engine.py`, `suggestions_service.py`, `dataset_ingestion.py`, and `scripts/import_dataset.py` to consume centralized configuration without altering default behavior or embedding machine-specific absolute paths. |
| **LOW-01** | **LOW** | `CostEstimateResponse.currency` defaulted statically to `"INR"`, mixed currencies were not explicitly separated, and missing `Source` metadata emitted `"Source metadata unavailable"` as a fallback `source_name`. | Updated `cost_estimate.py` and `cost_estimation_service.py` (with `app/utils/provenance.py`) to derive item and response currencies strictly from DB records (`currency_status`: `single_currency` / `mixed_currencies` / `unavailable`), split mixed-currency subtotals into `*_reference_totals_by_currency` maps without combining different currencies into one scalar total, flag blank currency rows as `missing_currency`, and set `source_name=None` with `source_metadata_status="unavailable"` instead of fabricating a string. |
| **LOW-02** | **LOW** | Pricing scope descriptions (`"Reference Standard Rate — Not hospital-specific"`, `"CGHS Bhopal Reference Rate — Not hospital-specific"`, `"PMBI Reference MRP..."`) were static service-layer constants rather than DB-backed metadata. | Added nullable `pricing_scope TEXT` to `sources` via Alembic migration `abe17b40e99d`, backfilled only the 3 verified pricing sources (`SRC_DIAG_LIST`, `SRC_CGHS_BPL`, `SRC_PMBI_MRP`), left registry sources (`SRC_HOSP_MP`, `SRC_DOC_ABDM`) `NULL`, and updated `diagnostic_prices_service.py`, `procedure_prices_service.py`, `medicines_service.py`, `sources_service.py`, and `cost_estimation_service.py` to resolve `pricing_scope` directly from `sources` — emitting `None` + `pricing_scope_status="unknown_unavailable"` whenever scope is `NULL` or unknown. |
| **LOW-03** | **LOW** | `_validate_cross_table_integrity` in `dataset_ingestion.py` emitted warnings whenever `doctor_hospital_affiliations.csv` or `accreditations.csv` contained non-zero rows, encoding a permanent 0-row assumption. | Removed the `Expected 0 rows ...` warning checks while keeping full FK (`doctor_id`, `hospital_id`, `source_id`), uniqueness (`(doctor_id, hospital_id)` pair), and accreditation date-range (`valid_to >= valid_from`) validation. Both empty (0-row) and verified non-empty CSVs are accepted cleanly without inventing records. |

---

## 2. Files Created and Modified

### Created
- `backend/alembic/versions/abe17b40e99d_add_source_pricing_scope.py` — Adds `sources.pricing_scope` (`TEXT`, nullable) and backfills the 3 verified pricing sources.
- `backend/app/utils/provenance.py` — Shared `resolve_pricing_scope()`, `normalize_currency()`, and `to_source_summary()` helpers (prevents duplicate logic across services).
- `reports/phase_7/PHASE_7A_1_REMEDIATION_REPORT.md` — This remediation report.

### Modified
- `backend/app/core/config.py` — Added centralized search threshold fields, `dataset_zip_path`, `parse_optional_dataset_zip_path`, and `get_dataset_zip_path()` using workspace-relative `DEFAULT_DATASET_ZIP_RELATIVE`.
- `backend/.env.example` — Added documented defaults for `SEARCH_MIN_FUZZY_QUERY_LENGTH`, `SEARCH_SIMILARITY_THRESHOLD`, `SEARCH_WORD_SIMILARITY_THRESHOLD`, `SUGGESTION_MIN_QUERY_LENGTH`, and commented `DATASET_ZIP_PATH`.
- `backend/app/models/source.py` — Added `pricing_scope: Mapped[str | None] = mapped_column(Text, nullable=True)`.
- `backend/app/schemas/common.py` — Added `pricing_scope: str | None = None` to `SourceSummary`.
- `backend/app/schemas/metadata.py` — Added `pricing_scope: str | None = None` to `SourceItem`.
- `backend/app/schemas/service.py` — Allowed `currency: str | None = None` on `EmbeddedDiagnosticPrice`.
- `backend/app/schemas/pricing.py` — Added nullable scopes and `pricing_scope_status: PricingScopeStatus` on `DiagnosticPriceItem`, `ProcedurePriceItem`, and `MedicinePriceItem`, plus nullable `currency`.
- `backend/app/schemas/cost_estimate.py` — Removed static `currency = "INR"` default; added `currency_status`, `pricing_scope_status`, `source_metadata_status`, `missing_currency` status, and per-currency subtotal maps (`*_reference_totals_by_currency`).
- `backend/app/services/search_engine.py` — Read fuzzy thresholds from `Settings` (`get_settings()` or explicit `settings` override).
- `backend/app/services/suggestions_service.py` — Read `suggestion_min_query_length` from `get_settings()`.
- `backend/app/services/dataset_ingestion.py` — Added `get_default_dataset_zip()`, `db_enriched_columns=("pricing_scope",)` on `sources` spec so `sources.csv` 6-column validation stays strict, and removed permanent 0-row warnings on `doctor_hospital_affiliations` and `accreditations`.
- `backend/scripts/import_dataset.py` — Resolved default archive path via `get_default_dataset_zip()` when `--zip-path` is not explicitly provided.
- `backend/app/services/diagnostic_prices_service.py`, `procedure_prices_service.py`, `medicines_service.py`, `sources_service.py`, `facilities_service.py`, `professionals_service.py`, `services_service.py`, `comparison_service.py`, `cost_estimation_service.py` — Replaced hardcoded pricing scope strings, currency fallback `"INR"`, and `"Source metadata unavailable"` with DB-derived provenance and explicit unavailable/mixed statuses.
- `backend/tests/{test_models.py,test_database.py,test_ingestion.py,test_search.py,test_api_v1.py,test_cost_estimation.py}` — Updated assertions and added targeted coverage for all remediation rules.

---

## 3. Database Migration Applied (`abe17b40e99d`)

- **Revision:** `abe17b40e99d_add_source_pricing_scope` (`down_revision = '1160783d8305'`)
- **Upgrade Operations Executed Against Supabase PostgreSQL (`17.12`):**
  ```sql
  ALTER TABLE sources ADD COLUMN pricing_scope TEXT;
  UPDATE sources SET pricing_scope='Reference Standard Rate — Not hospital-specific' WHERE source_id = 'SRC_DIAG_LIST';
  UPDATE sources SET pricing_scope='CGHS Bhopal Reference Rate — Not hospital-specific' WHERE source_id = 'SRC_CGHS_BPL';
  UPDATE sources SET pricing_scope='PMBI Reference MRP (per source unit_size) — Not guaranteed pharmacy selling price' WHERE source_id = 'SRC_PMBI_MRP';
  ```
- **Downgrade Support:** `op.drop_column('sources', 'pricing_scope')` cleanly reverts the column if rolled back.

---

## 4. Documented Source Evidence Used for `sources.pricing_scope`

Inspected `sources.csv` inside `Dataset/Arogyaone_Final_Dataset.zip` and existing verified Phase 0/4/6 specifications (`AROGYAONE_PREBUILD_BACKEND_AUDIT.md`, `documentation/API_CONTRACT_V1.md`):

| `source_id` | `source_type` | `source_name` (from `sources.csv`) | Backfilled `pricing_scope` | Basis |
| :--- | :--- | :--- | :--- | :--- |
| `SRC_DIAG_LIST` | `reference_tariff` | `User-supplied Laboratory & Radiology Standard Price List` | `Reference Standard Rate — Not hospital-specific` | Standard reference tariff catalog not tied to individual facilities (`API_CONTRACT_V1.md` L75, L256) |
| `SRC_CGHS_BPL` | `reference_tariff` | `CGHS Package Rate List, Bhopal (1,856 procedures/investigations PDF)` | `CGHS Bhopal Reference Rate — Not hospital-specific` | CGHS Bhopal official rate list effective `2024-02-01` (`AROGYAONE_PREBUILD_BACKEND_AUDIT.md` L251–252) |
| `SRC_PMBI_MRP` | `product_mrp_list` | `PMBI Product List PDF (195 pages, 2,453 products, Sr. No. 1-2453)` | `PMBI Reference MRP (per source unit_size) — Not guaranteed pharmacy selling price` | PMBI product MRP schedule per listed `unit_size` (not retail pharmacy quote) |
| `SRC_HOSP_MP` | `government_registry` | `Hospitals_and_healthcare_facilities.zip (19 + 3 MP district exports)` | `NULL` (preserved empty) | Hospital registry only; no hospital pricing data exists |
| `SRC_DOC_ABDM` | `government_registry` | `ABDM Healthcare Professionals Registry (deduplicated by HP-ID)` | `NULL` (preserved empty) | Healthcare professional registry only; no pricing data exists |

---

## 5. Automated Test Results

Executed in `D:\PROGRAMING FILE\Arogyaone\backend` via `.venv\Scripts\python.exe -m pytest -v`:
- `tests/test_api_v1.py`: 9 passed *(includes new `test_unknown_pricing_scope_not_invented_for_unverified_source`)*
- `tests/test_comparisons.py`: 3 passed
- `tests/test_cost_estimation.py`: 7 passed *(updated `test_missing_source_metadata_handled_gracefully` + added `test_currency_derived_from_db_mixed_and_missing_currency_handling`)*
- `tests/test_database.py`: 7 passed *(added `test_centralized_search_and_dataset_config_defaults_and_overrides`)*
- `tests/test_health.py`: 10 passed
- `tests/test_ingestion.py`: 7 passed *(added `test_non_empty_affiliations_and_accreditations_import_and_dataset_path_overrides`)*
- `tests/test_models.py`: 5 passed *(updated for `sources.pricing_scope` and head `abe17b40e99d`)*
- `tests/test_search.py`: 5 passed *(updated for centralized `Settings` threshold checks & override verification)*
- **Result:** **`53 passed, 1 warning`** in `5.51s` (`StarletteDeprecationWarning` on `httpx`/`starlette.testclient`).

---

## 6. Live Supabase Verification

Verified read-only against live Supabase PostgreSQL after `alembic upgrade head`:
- **Applied Alembic Version:** `abe17b40e99d`
- **Dataset Parity:** `csv_total: 5254`, `db_total: 5254`, `counts_match_exact: true`
- **Integrity Invariants Unchanged:**
  - `diag_missing_price_rows: 1` (`DIAG_0042` remains `NULL`)
  - `proc_deleted_null_rate_rows: 28`
  - `zero_mrp_rows: 353`
  - `facility_locations_null_coords: 233`
  - `doctors_null_reg_year: 16`
  - `affiliations_count: 0`, `accreditations_count: 0`
- **Live Endpoints Verified (`200 OK`):**
  - `GET /health` -> `database: "connected"`
  - `GET /api/v1/sources` -> returns all 5 `sources` with live counts (`1856`, `318`, `156`, `466`, `2453`) and exact DB-stored `pricing_scope` values (`null` on registries)
  - `GET /api/v1/diagnostic-prices` -> `DIAG_0001`, `currency: "INR"`, `price_scope: "Reference Standard Rate — Not hospital-specific"`, `pricing_scope_status: "verified"`
  - `GET /api/v1/procedure-prices` -> `CGHS_0001`, `currency: "INR"`, `tariff_scope: "CGHS Bhopal Reference Rate — Not hospital-specific"`, `pricing_scope_status: "verified"`
  - `GET /api/v1/medicines` -> `drug_code: 701`, `currency: "INR"`, `pricing_scope: "PMBI Reference MRP (per source unit_size) — Not guaranteed pharmacy selling price"`, `pricing_scope_status: "verified"`
  - `POST /api/v1/cost-estimates` -> `currency: "INR"`, `currency_status: "single_currency"`, `patient_payable_total: null`, `source_metadata_status: "available"`, `pricing_scope_status: "verified"`, and preserved `missing_price` / `zero_mrp_not_published` statuses
  - `POST /api/v1/comparisons/facilities` -> `facility_count: 2`, `ranking_applied: false`, `source_pricing_scopes: [null]`

---

## 7. Before-and-After Behavior

| Capability | Before Remediation | After Remediation |
| :--- | :--- | :--- |
| Search thresholds & dataset ZIP path | Scattered module constants (`search_engine.py`, `suggestions_service.py`, `dataset_ingestion.py`) | Centralized in `Settings` (`app/core/config.py`) with `.env` overrides + CLI `--zip-path` support |
| Cost estimate currency handling | Top-level `currency: str = "INR"` static schema default; mixed currencies could add blindly | Derived from queried DB rows (`single_currency`, `mixed_currencies`, `unavailable`); mixed currencies keep scalar totals `null` and populate `*_reference_totals_by_currency` |
| Missing `Source` metadata handling | Emitted fabricated string `"Source metadata unavailable"` in `source_name` | Sets `source_name: null`, `source_metadata_status: "unavailable"`, `pricing_scope: null`, `pricing_scope_status: "unknown_unavailable"` with warning |
| Diagnostic/CGHS/PMBI pricing scopes | Static strings in service files | Read dynamically from PostgreSQL `sources.pricing_scope`; `NULL`/unverified sources yield `None` + `pricing_scope_status: "unknown_unavailable"` |
| Affiliations / accreditations ingestion | Warned when CSV row counts `!= 0` | Accepts both `0`-row and verified non-empty CSVs while enforcing all FK, uniqueness, and date-range constraints |

---

## 8. Remaining Limitations

- **Clinical & Facility Data Gaps (Unchanged from Phase 7A):** The database still contains `0` doctor-hospital affiliations, `0` NABH/NABL accreditations, `0` street addresses/coordinates, `0` verified hospital-specific price schedules, and no curated symptom-to-specialty or emergency red-flag tables.
- **`sources.csv` Archive Schema vs. Live DB Enrichment:** `sources.csv` inside the immutable original ZIP retains its 6 original CSV columns; if re-importing a fresh database from CSV alone, `sources.pricing_scope` starts `NULL` and receives its verified backfill via Alembic migration (`abe17b40e99d`) or explicit curated updates.
- **Test Warning:** `starlette.testclient` emits `StarletteDeprecationWarning` recommending `httpx2`; non-blocking and unrelated to data integrity.
