# AROGYAONE — CROSS-PHASE HARDCODING & DATA-PROVENANCE AUDIT

**Audit Date:** 2026-12-21  
**Project Root:** `D:\PROGRAMING FILE\Arogyaone`  
**Scope:** Phases 1–6 Backend (`backend/app/`, `backend/alembic/`, `backend/scripts/`, `backend/tests/`, configuration & live Supabase PostgreSQL)  
**Mode:** Audit Only (Zero modifications to Python source code, SQLAlchemy models, Alembic migrations, APIs, `.env`, or Supabase records)  
**Overall Production Data-Integrity Verdict:** **PASS WITH ISSUES** *(Zero CRITICAL or HIGH data-fabrication/security defects; 1 MEDIUM centralization issue and 3 LOW hardcoded-scope/default observations documented below)*

---

## 1. Audit Scope & Methodology

This audit evaluated the complete Arogyaone backend across Phases 1–6 to verify whether every healthcare record, metric, suggestion, price, and provenance field returned by the API originates from live Supabase PostgreSQL (`17.12`) and verified archive CSVs (`Dataset/Arogyaone_Final_Dataset.zip`), with zero hardcoded healthcare fallbacks, fabricated records, or secret leaks.

Verification combined:
1. Automated Python AST literal scanning across all source files under `backend/app/`, `backend/alembic/`, and `backend/scripts/`.
2. Manual line-by-line review of entrypoints, configuration, exception handlers, SQLAlchemy models, Pydantic schemas, Alembic migrations, domain services, ingestion engine, and test fixtures.
3. Read-only live PostgreSQL count, foreign-key orphan, and null/flag integrity verification against `Dataset/Arogyaone_Final_Dataset.zip`.
4. Read-only FastAPI `TestClient(app)` probes hitting live Supabase endpoints without dependency overrides.
5. Full automated `pytest -v` regression execution.

---

## 2. Files and Modules Inspected

- **Root & Configuration:** `backend/.env.example`, `backend/.gitignore`, `backend/alembic.ini`, `backend/alembic/env.py` *(Note: `backend/.env` was intentionally not read or printed to preserve secret hygiene)*
- **Alembic Migrations:**
  - `backend/alembic/versions/997ac06909fa_initial_schema.py`
  - `backend/alembic/versions/1160783d8305_add_pg_trgm_search_indexes.py`
- **Core & Entrypoint:** `backend/app/main.py`, `backend/app/core/config.py`, `backend/app/core/exceptions.py`, `backend/app/core/logging.py`
- **Database & Models:** `backend/app/db/base.py`, `backend/app/db/session.py`, `backend/app/db/dependencies.py`, `backend/app/models/__init__.py`, and all 10 ORM model modules (`source.py`, `hospital.py`, `facility_location.py`, `doctor.py`, `doctor_hospital_affiliation.py`, `accreditation.py`, `medical_service.py`, `diagnostic_price.py`, `procedure_price.py`, `medicine_price.py`)
- **API v1 Router & Endpoints:** `backend/app/api/v1/router.py`, `health.py`, `facilities.py`, `professionals.py`, `services.py`, `diagnostic_prices.py`, `procedure_prices.py`, `medicines.py`, `sources.py`, `metadata.py`, `search.py`, `cost_estimates.py`, `comparisons.py`
- **Schemas & Utilities:** `backend/app/schemas/{common.py,facility.py,professional.py,service.py,pricing.py,metadata.py,search.py,cost_estimate.py,comparison.py}`, `backend/app/utils/{pagination.py,search.py}`
- **Service & Ingestion Layer:** `backend/app/services/{facilities_service.py,professionals_service.py,services_service.py,diagnostic_prices_service.py,procedure_prices_service.py,medicines_service.py,sources_service.py,metadata_service.py,search_engine.py,suggestions_service.py,cost_estimation_service.py,comparison_service.py,dataset_ingestion.py}`, `backend/scripts/import_dataset.py`
- **Tests:** `backend/tests/{test_health.py,test_database.py,test_models.py,test_ingestion.py,test_api_v1.py,test_search.py,test_cost_estimation.py,test_comparisons.py}`

---

## 3. Hardcoded Healthcare Data Findings

**Result: Zero fabricated or hardcoded healthcare entities found in production code (`app/`, `alembic/`, `scripts/`).**

Verified specifics:
- No hospital names, hospital IDs, contact numbers, doctor names, registration numbers, medicine names/MRPs, diagnostic prices, CGHS rates, coordinates, street addresses, ratings, or clinical rules appear anywhere in `app/` or `alembic/`.
- Facility filter facets (`districts`, `states`, `hospital_types`, `empanelment_types`, `specialty_codes`) are queried dynamically via `DISTINCT` and pipe-code parsing in `backend/app/services/facilities_service.py` (L166–191).
- Facility details return live `accreditations` (`[]` / `accreditations_available: false`) and `linked_professionals` (`[]` / `affiliations_available: false`) directly from PostgreSQL tables rather than assuming accreditation or staff links (`facilities_service.py` L210–254).
- All synthetic sample records (`HOSP_BPL_1`, `H1`–`H6`, `DIAG_0001`, `DIAG_0042`, `CGHS_NULL_RATE`, `drug_code=701`, etc.) are strictly confined to `backend/tests/*.py`, where fixtures spin up isolated in-memory `"sqlite://"` (`StaticPool`) databases or temporary ZIP files and always invoke `app.dependency_overrides.clear()` in `finally:` blocks (e.g., `test_api_v1.py` L320–325, `test_search.py` L352–357, `test_cost_estimation.py` L221–227, `test_comparisons.py` L84–90).

---

## 4. Static Fallback and Mock Response Findings

**Result: No endpoint returns static or fabricated healthcare fallback data on empty results or database errors.**

- **Database failures (`SQLAlchemyError`)** are intercepted by `sqlalchemy_exception_handler` in `backend/app/core/exceptions.py` (L161–176), logging only the exception class name (`type(exc).__name__`) and returning HTTP `503` (`DATABASE_UNAVAILABLE`) with `"A temporary database error occurred."` and `details: None`.
- **Health readiness (`GET /health`)** executes `SELECT 1` in `backend/app/db/session.py` (L61–70) and returns HTTP `503` (`status: "degraded"`, `database: "disconnected"`) when unreachable (`backend/app/api/v1/endpoints/health.py` L43–63).
- **Search suggestions (`GET /api/v1/search/suggestions`)** queries the 5 live PostgreSQL entity tables via `build_search_plan` and returns `{items: [], total: 0}` when `q` is empty, whitespace-only, shorter than `MIN_SUGGESTION_QUERY_LEN`, or unmatched (`backend/app/services/suggestions_service.py` L30–40, L242–258).
- **Cost estimation (`POST /api/v1/cost-estimates`)** rejects unknown IDs with HTTP `404` `RESOURCE_NOT_FOUND` (`cost_estimation_service.py` L88–107), marks missing diagnostic/procedure rates as unavailable rather than substituting `0.00` (L152–177, L271–299), marks zero-MRP PMBI medicines as `zero_mrp_not_published` (L318–340), excludes deleted/cross-reference CGHS entries (`L205–237`), and always sets `patient_payable_total = None` (L387).
- **Facility comparison (`POST /api/v1/comparisons/facilities`)** validates duplicates (`400`, `comparison_service.py` L44–57), raises `404` if any requested ID is missing without silently dropping items (L67–74), sets `ranking_applied = False` (L185), and exposes all 8 unavailable field dimensions in `unavailable_comparison_fields` (L27–36).
- **One defensive fallback string** exists in `cost_estimation_service.py` L133 (`"Source metadata unavailable"`), documented as Finding `LOW-01` below.

---

## 5. Database and Ingestion Integrity Findings

Read-only verification against live Supabase PostgreSQL (`aws-1-ap-northeast-1.pooler.supabase.com`) and `Dataset/Arogyaone_Final_Dataset.zip` confirmed exact parity with zero synthetic production rows:

| Table | CSV Rows | Live PostgreSQL Rows | Integrity / Null / Flag Check |
| :--- | ---: | ---: | :--- |
| `sources` | `5` | `5` | Original `NULL` `original_url` preserved |
| `hospitals` | `233` | `233` | `0` `source_id` FK orphans |
| `facility_locations` | `233` | `233` | `0` hospital FK orphans; `233` with `latitude/longitude = NULL` |
| `doctors` | `156` | `156` | `0` `source_id` FK orphans; `16` with `registration_year = NULL` |
| `medical_services` | `159` | `159` | `0` `source_id` FK orphans |
| `diagnostic_prices` | `159` | `159` | `0` `service_id` FK orphans; `1` missing price row (`DIAG_0042` preserved `NULL`) |
| `procedure_prices` | `1,856` | `1,856` | `0` `source_id` FK orphans; `28` deleted/cross-ref rows with `NULL` rates |
| `medicine_prices` | `2,453` | `2,453` | `0` `source_id` FK orphans; `353` zero-MRP rows flagged `is_zero_mrp=true` |
| `doctor_hospital_affiliations` | `0` | `0` | Intentionally empty |
| `accreditations` | `0` | `0` | Intentionally empty |
| **Combined Total** | **`5,254`** | **`5,254`** | **`counts_match_exact = true`, `fk_orphans = 0`** |

Migration review (`997ac06909fa_initial_schema.py` L222–239; `1160783d8305_add_pg_trgm_search_indexes.py`) confirms zero seed `INSERT` statements, strict SQL `CHECK` constraints (`deleted_proc_null_rates`, `price_missing_consistency`, `zero_mrp_consistency`), RLS enabled on all 10 tables, and `PUBLIC`/`anon`/`authenticated` privileges revoked.

---

## 6. Source Provenance Findings

Live API probes against Supabase confirmed authentic PostgreSQL provenance across all representative routes:
- `GET /health` -> HTTP `200`, `{"status": "ok", "database": "connected"}`
- `GET /api/v1/meta/summary` -> HTTP `200`, live counts (`hospitals: 233`, `professionals: 156`, `medical_services: 159`, `diagnostic_prices: 159`, `procedure_prices: 1856`, `active_procedure_prices: 1828`, `medicine_prices: 2453`, `priced_medicines: 2100`, `zero_mrp_medicines: 353`, `affiliations: 0`, `accreditations: 0`, `sources: 5`; `hospital_districts_count: 22`, `facilities_with_coordinates: 0`)
- `GET /api/v1/sources` -> HTTP `200`, `total_sources: 5` (`SRC_CGHS_BPL`, `SRC_DIAG_LIST`, `SRC_DOC_ABDM`, `SRC_HOSP_MP`, `SRC_PMBI_MRP`) with `UNION ALL` live child counts (`sources_service.py` L36–58)
- `GET /api/v1/facilities?district=Bhopal&page_size=2` -> HTTP `200`, `total_items: 14`, `has_coordinates: false`, `source_ids: ["SRC_HOSP_MP"]`
- `GET /api/v1/professionals?page_size=2` -> HTTP `200`, `total_items: 156`, `affiliations_available: false`
- `GET /api/v1/services?page_size=2` -> HTTP `200`, `total_items: 159`
- `GET /api/v1/diagnostic-prices/DIAG_0042` -> HTTP `200`, `price: null`, `is_price_missing: true`, `price_status: "not_listed"`
- `GET /api/v1/procedure-prices?page_size=2` -> HTTP `200`, `total_items: 1828`, `tariff_scope: "CGHS Bhopal Reference Rate — Not hospital-specific"`
- `GET /api/v1/medicines?exclude_zero_mrp=false&page_size=2` -> HTTP `200`, `total_items: 2453`
- `GET /api/v1/search/suggestions?q=Bhopal&limit=5` -> HTTP `200`, `total: 5` real hospital IDs (`HOSP23P159523`, `HOSP23G77495`, `HOSP23G100126`, `HOSP23G120859`, `HOSP23G06524`)
- `POST /api/v1/cost-estimates` (mixed priced diagnostic + `DIAG_0042` + active CGHS + zero-MRP medicine) -> HTTP `200`, `patient_payable_total: null`, statuses `["available", "missing_price", "available", "zero_mrp_not_published"]`, `source_ids: ["SRC_DIAG_LIST", "SRC_CGHS_BPL", "SRC_PMBI_MRP"]`
- `POST /api/v1/comparisons/facilities` (2 Bhopal hospitals) -> HTTP `200`, `ranking_applied: false`, `unavailable_comparison_fields` length `8`, `source_ids: ["SRC_HOSP_MP"]`

---

## 7. Credential and Configuration Findings

- **Database secret isolation:** `Settings.database_url` (`backend/app/core/config.py` L50–53) uses `pydantic.SecretStr | None`, preventing credential exposure in `repr(settings)` or `str(settings)`.
- **Safe URL normalization:** `get_sqlalchemy_database_url()` (`config.py` L97–111) normalizes driver schemes to `postgresql+psycopg` and enforces `sslmode=require` without logging secrets.
- **Alembic hygiene:** `backend/alembic.ini` L7 keeps `sqlalchemy.url` empty; `backend/alembic/env.py` L21–23 reads the normalized URL at runtime.
- **Git & env hygiene:** `backend/.gitignore` L28–30 excludes `.env` and `.env.*` while tracking `.env.example` (which uses placeholder values).
- **Safe CORS baseline:** `allow_credentials=False` in `backend/app/main.py` L117; localhost origins (`localhost:3000`, `127.0.0.1:3000`, `localhost:5173`, `127.0.0.1:5173` at `config.py` L39–43) can be overridden via `CORS_ORIGINS`. *(Production deployments must configure `CORS_ORIGINS` explicitly.)*

---

## 8. Acceptable Application Constants & Fixed Logic

The following fixed values in `backend/` are **legitimate application logic**, not prohibited healthcare hardcoding:
- **Search ranking & query rules (`app/services/search_engine.py` L95, L101, L109–115, `app/utils/search.py`):** Tiered weights (`100.0` exact > `80.0` prefix > `60.0` substring > `50.0`/`30.0` secondary > `pg_trgm` fuzzy `10.0`/`5.0`) and `LIKE` wildcard escaping.
- **Validation bounds & pagination allowlists (`app/api/v1/endpoints/*.py`, `app/schemas/*.py`, `app/utils/pagination.py`):** `page >= 1`, `1 <= page_size <= 100`, `limit <= 25` suggestions, `2 <= len(hospital_ids) <= 5`, `1 <= len(items) <= 50`, `0 < quantity <= 1000`, `registration_year` bounds `[1900, 2100]`, explicit `*_SORT_COLUMNS` dicts, `ConfigDict(extra="forbid")` on request models.
- **Monetary math (`app/services/cost_estimation_service.py` L40–42):** `Decimal` arithmetic rounded to `0.01` via `ROUND_HALF_UP`.
- **Schema check constraints (`alembic/versions/997ac06909fa_initial_schema.py`, `app/models/*.py`):** Validating `source_type` enum set (`'government_registry'`, `'reference_tariff'`, `'product_mrp_list'`), non-negative prices/rates, valid lat/lng bounds `[-90, 90]` / `[-180, 180]`, and `is_zero_mrp = (mrp = 0)`.
- **Explicit honesty/safety disclaimers (`cost_estimation_service.py` L29–37, `medicines_service.py` L16, `professionals_service.py` L15–18, `comparison_service.py` L27–36):** Mandatory warnings explaining zero-MRP non-free status, absent hospital affiliations, absent prices, and non-computable patient bills.

---

## 9. Severity-Wise Issue Inventory

| ID | Severity | File & Line | Actual Code Behaviour | Why Problematic | Recommended Correction | Affects Production? |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **MED-01** | **MEDIUM** | `backend/app/services/search_engine.py` L14–16; `backend/app/services/suggestions_service.py` L19; `backend/app/services/dataset_ingestion.py` L32–34 | Tunable algorithm thresholds (`MIN_FUZZY_QUERY_LENGTH = 3`, `SIMILARITY_THRESHOLD = 0.30`, `WORD_SIMILARITY_THRESHOLD = 0.48`, `MIN_SUGGESTION_QUERY_LEN = 2`) and `DEFAULT_DATASET_ZIP` are module-level constants rather than fields on `Settings` (`backend/app/core/config.py`). | Does not fabricate data, but prevents runtime tuning via environment variables across dev/staging/prod without editing Python code. | Expose search thresholds, suggestion minimum length, and optional dataset archive path in `Settings` with safe defaults. | **Minor** (configuration flexibility only; search results remain DB-backed) |
| **LOW-01** | **LOW** | `backend/app/services/cost_estimation_service.py` L127–135; `backend/app/schemas/cost_estimate.py` L124 | `CostEstimateResponse.currency` defaults to `"INR"` at schema level (L124), and `_register_source` returns `"Source metadata unavailable"` with a warning if `src is None` (L133). | Line items read `diag.currency`/`proc.currency`/`med.currency` from DB, so top-level `"INR"` is safe for current INR-only tables but would mismatch if mixed currencies were ever imported; `"Source metadata unavailable"` is unreachable under FK constraints unless DB integrity breaks. | Derive response currency dynamically from queried items (or emit `"MIXED"` if heterogeneous) and raise/log integrity error rather than silently displaying fallback source text if FK parent is missing. | **No** (all current dataset rows use `INR` and valid `sources` FKs) |
| **LOW-02** | **LOW** | `backend/app/services/procedure_prices_service.py` L17; `backend/app/services/diagnostic_prices_service.py` L16; `backend/app/services/cost_estimation_service.py` L22–27, L34–37 | Scope labels and disclaimers (`"CGHS Bhopal Reference Rate — Not hospital-specific"`, `"Diagnostic Reference Standard Rate — Not a hospital quotation"`, `"PMBI Reference MRP..."`) are static strings rather than templates populated from `sources.source_name`. | Accurate for all current 5 sources (`SRC_CGHS_BPL`, `SRC_DIAG_LIST`, `SRC_PMBI_MRP`), but assumes future procedure tariffs will also originate from CGHS Bhopal. | Generate scope labels from `Source` metadata (`source.source_name` / `source_type`) if multi-city tariffs are introduced in future phases. | **No** (accurately reflects current imported sources) |
| **LOW-03** | **LOW** | `backend/app/services/dataset_ingestion.py` L550–559 | `_validate_cross_table_integrity` appends a warning if `len(parsed_tables["doctor_hospital_affiliations"]) != 0` or `len(parsed_tables["accreditations"]) != 0`. | Reflects Phase 3 archive rules accurately today, but assumes future verified datasets will remain 0-row for those two tables until ingestion logic is updated. | Replace fixed `!= 0` warning expectation with a configurable strict-empty flag when verified affiliation/accreditation data becomes available. | **No** (offline ingestion check only; both tables are `0` rows) |

---

## 10. Summary of Recommended Corrections (Post-Audit)

1. Move `MIN_FUZZY_QUERY_LENGTH`, `SIMILARITY_THRESHOLD`, `WORD_SIMILARITY_THRESHOLD`, `MIN_SUGGESTION_QUERY_LEN`, and `DEFAULT_DATASET_ZIP` into `Settings` (`app/core/config.py`) so operational tuning does not require code changes.
2. Derive top-level `CostEstimateResponse.currency` from actual database line-item currencies instead of a schema-level `"INR"` default.
3. Parameterize tariff-scope labels from `sources` metadata if additional regional CGHS cities or new tariff sources are added later.

*(No urgent hotfixes are required prior to continuing Phase 7 planning.)*

---

## 11. Test Results

Command executed in `D:\PROGRAMING FILE\Arogyaone\backend` with `.venv\Scripts\python.exe -m pytest -v`:
- `tests/test_api_v1.py`: 8 passed
- `tests/test_comparisons.py`: 3 passed
- `tests/test_cost_estimation.py`: 6 passed
- `tests/test_database.py`: 6 passed
- `tests/test_health.py`: 10 passed
- `tests/test_ingestion.py`: 6 passed
- `tests/test_models.py`: 5 passed
- `tests/test_search.py`: 5 passed
- **Total:** **`49 passed, 1 warning`** (`StarletteDeprecationWarning` regarding `httpx` with `starlette.testclient`) — zero failures, zero skipped tests.

---

## 12. Overall Production Data-Integrity Verdict

### **VERDICT: PASS WITH ISSUES**

The Arogyaone backend enforces strict database-first data provenance across Phases 1–6:
- **0 CRITICAL** and **0 HIGH** findings.
- All `5,254` dataset records reside in Supabase PostgreSQL with exact CSV-to-DB count parity, zero foreign-key orphans, intact `NULL`/zero-MRP/deleted-procedure flags, RLS enabled, and zero leaked credentials.
- All healthcare endpoints (`facilities`, `professionals`, `services`, `diagnostic-prices`, `procedure-prices`, `medicines`, `sources`, `meta/summary`, `search/suggestions`, `cost-estimates`, `comparisons/facilities`) query live PostgreSQL and transparently expose missing coordinates, missing prices, empty accreditations, empty doctor affiliations, and non-computable patient-payable totals.
- Only **1 MEDIUM** maintainability issue (search/ingestion thresholds defined outside `Settings`) and **3 LOW** forward-compatibility observations exist.
