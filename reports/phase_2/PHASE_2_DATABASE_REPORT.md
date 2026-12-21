# AROGYAONE — PHASE 2: POSTGRESQL DATABASE & SUPABASE INTEGRATION REPORT

**Date:** 2026-12-21  
**Project Root:** `D:\PROGRAMING FILE\Arogyaone`  
**Runtime:** Python `3.13.15` (`backend/.venv`)  
**Phase Status:** **Complete (All 10 tables migrated, RLS enabled, 0 data rows, 21/21 tests passed)**

---

## 1. Database Connection Verification

- **Connection Method:** Synchronous SQLAlchemy `2.1.10` engine with `psycopg` v3 (`3.3.10`) connecting to Supabase Session Pooler (port `5432`, `sslmode=require`, `pool_size=3`, `max_overflow=2`, `pool_timeout=30`, `pool_recycle=300`, `pool_pre_ping=True`).
- **Configuration Security:** `DATABASE_URL` is loaded from `backend/.env` via `pydantic-settings` (`SecretStr`) and normalized to `postgresql+psycopg://` with `sslmode=require`. No credentials are logged, printed, or exposed in API/exception responses.
- **Live Connectivity Checks:**
  - `SELECT 1` (`check_database_connectivity()`): **`True`**
  - PostgreSQL Server Version: `PostgreSQL 17.12 on x86_64-pc-linux-gnu, compiled by gcc (GCC) 15.2.0, 64-bit`
  - Client TLS (`pgconn.ssl_in_use`): **`True`** (Note: `pg_stat_ssl` inside backend Postgres shows `(False, None, None)` because Supavisor Session Pooler terminates client TLS at the pooler edge and proxies over internal VPC.)
  - Live `GET http://127.0.0.1:8000/health` (Uvicorn): `{"status":"ok","application":"Arogyaone API","version":"0.1.0","database":"connected"}` (`HTTP 200`).

---

## 2. Installed Dependency Versions (`backend/requirements.txt`)

`uv pip check` verified `36` installed packages with zero conflicts (`All installed packages are compatible`).

- **Phase 2 Additions:**
  - `sqlalchemy==2.1.10`
  - `alembic==1.20.1`
  - `psycopg==3.3.10`
  - `psycopg-binary==3.3.10`
  - `mako==1.4.3`, `markupsafe==3.0.4`, `tzdata==2026.6`
- **Retained Phase 1 Core Packages:** `fastapi==0.168.3`, `uvicorn==0.58.0`, `pydantic==2.14.4`, `pydantic-settings==2.16.4`, `pytest==9.2.0`, `httpx==0.29.0`.
- **Excluded:** No `psycopg2`, AI SDKs, LangChain, or LangGraph installed.

---

## 3–8. Implemented PostgreSQL Tables, Types, Keys, Constraints & Indexes

All 10 SQLAlchemy 2.0 ORM models in `backend/app/models/` match the exact CSV headers in `Dataset/Arogyaone_Final_Dataset.zip` (verified dynamically by `tests/test_models.py`). All foreign keys enforce `ON DELETE RESTRICT`.

### 1. `sources` (`app/models/source.py`)
- **Columns & Types:** `source_id` (`TEXT`, NOT NULL), `source_name` (`TEXT`, NOT NULL), `original_url` (`TEXT`, NULL), `collection_date` (`DATE`, NULL), `effective_date` (`DATE`, NULL), `source_type` (`VARCHAR(64)`, NOT NULL)
- **PK:** `pk_sources (source_id)`
- **FKs / Uniques:** None
- **Check Constraints:** `ck_sources_valid_source_type` (`source_type IN ('government_registry', 'reference_tariff', 'product_mrp_list')`)
- **Indexes:** `pk_sources`

### 2. `hospitals` (`app/models/hospital.py`)
- **Columns & Types:** `hospital_id` (`TEXT`, NOT NULL), `source_serial_no` (`INTEGER`, NOT NULL), `hospital_name` (`TEXT`, NOT NULL), `district` (`VARCHAR(100)`, NOT NULL), `state` (`VARCHAR(100)`, NOT NULL), `hospital_type` (`VARCHAR(64)`, NOT NULL), `empanelment_type` (`VARCHAR(32)`, NOT NULL), `hospital_contact` (`TEXT`, NOT NULL), `application_status` (`VARCHAR(100)`, NOT NULL), `specialities_selected` (`TEXT`, NOT NULL), `current_specialities` (`TEXT`, NOT NULL), `upgraded_specialities` (`TEXT`, NULL), `onboarded_convergence_scheme` (`BOOLEAN`, NOT NULL), `submitted_date` (`DATE`, NULL), `status_updated_date` (`DATE`, NULL), `source_id` (`TEXT`, NOT NULL)
- **PK:** `pk_hospitals (hospital_id)`
- **FKs:** `fk_hospitals_source_id_sources (source_id -> sources.source_id ON DELETE RESTRICT)`
- **Unique:** `uq_hospitals_source_serial_no (source_serial_no)`
- **Check Constraints:** `ck_hospitals_positive_source_serial_no` (`source_serial_no > 0`)
- **Indexes:** `pk_hospitals`, `uq_hospitals_source_serial_no`, `ix_hospitals_district`, `ix_hospitals_hospital_type`, `ix_hospitals_empanelment_type`, `ix_hospitals_source_id`

### 3. `facility_locations` (`app/models/facility_location.py`)
- **Columns & Types:** `hospital_id` (`TEXT`, NOT NULL), `address` (`TEXT`, NULL), `locality` (`TEXT`, NULL), `district` (`VARCHAR(100)`, NOT NULL), `state` (`VARCHAR(100)`, NOT NULL), `pin_code` (`VARCHAR(16)`, NULL), `latitude` (`NUMERIC(9,6)`, NULL), `longitude` (`NUMERIC(9,6)`, NULL), `source_id` (`TEXT`, NOT NULL)
- **PK:** `pk_facility_locations (hospital_id)`
- **FKs:** `fk_facility_locations_hospital_id_hospitals`, `fk_facility_locations_source_id_sources` (`ON DELETE RESTRICT`)
- **Check Constraints:** `ck_facility_locations_valid_latitude` (`-90..90` or NULL), `ck_facility_locations_valid_longitude` (`-180..180` or NULL)
- **Indexes:** `pk_facility_locations`, `ix_facility_locations_district`, `ix_facility_locations_state`, `ix_facility_locations_source_id`

### 4. `doctors` (`app/models/doctor.py`)
- **Columns & Types:** `doctor_id` (`TEXT`, NOT NULL), `hp_id` (`TEXT`, NOT NULL), `registration_number` (`TEXT`, NOT NULL), `doctor_name` (`TEXT`, NOT NULL), `doctor_category` (`VARCHAR(64)`, NOT NULL), `registering_council` (`TEXT`, NOT NULL), `registration_year` (`INTEGER`, NULL), `source_note` (`TEXT`, NULL), `source_id` (`TEXT`, NOT NULL)
- **PK:** `pk_doctors (doctor_id)`
- **FKs:** `fk_doctors_source_id_sources (source_id -> sources.source_id ON DELETE RESTRICT)`
- **Unique:** `uq_doctors_hp_id (hp_id)`, `uq_doctors_registration_number (registration_number)`
- **Check Constraints:** `ck_doctors_valid_registration_year` (`1900..2100` or NULL)
- **Indexes:** `pk_doctors`, `uq_doctors_hp_id`, `uq_doctors_registration_number`, `ix_doctors_doctor_name`, `ix_doctors_doctor_category`, `ix_doctors_source_id`

### 5. `doctor_hospital_affiliations` (`app/models/doctor_hospital_affiliation.py`)
- **Columns & Types:** `affiliation_id` (`TEXT`, NOT NULL), `doctor_id` (`TEXT`, NOT NULL), `hospital_id` (`TEXT`, NOT NULL), `affiliation_source` (`TEXT`, NOT NULL), `verification_status` (`VARCHAR(64)`, NOT NULL), `source_id` (`TEXT`, NOT NULL)
- **PK:** `pk_doctor_hospital_affiliations (affiliation_id)`
- **FKs:** `doctor_id -> doctors.doctor_id`, `hospital_id -> hospitals.hospital_id`, `source_id -> sources.source_id` (`ON DELETE RESTRICT`)
- **Unique:** `doctor_hospital_pair (doctor_id, hospital_id)`
- **Indexes:** `pk_doctor_hospital_affiliations`, `doctor_hospital_pair`, `ix_doctor_hospital_affiliations_doctor_id`, `ix_doctor_hospital_affiliations_hospital_id`, `ix_doctor_hospital_affiliations_source_id`

### 6. `accreditations` (`app/models/accreditation.py`)
- **Columns & Types:** `accreditation_id` (`TEXT`, NOT NULL), `hospital_id` (`TEXT`, NOT NULL), `accreditation_type` (`VARCHAR(64)`, NOT NULL), `accreditation_number` (`TEXT`, NULL), `valid_from` (`DATE`, NULL), `valid_to` (`DATE`, NULL), `source_id` (`TEXT`, NOT NULL), `verification_status` (`VARCHAR(64)`, NOT NULL)
- **PK:** `pk_accreditations (accreditation_id)`
- **FKs:** `hospital_id -> hospitals.hospital_id`, `source_id -> sources.source_id` (`ON DELETE RESTRICT`)
- **Check Constraints:** `ck_accreditations_valid_date_range` (`valid_from IS NULL OR valid_to IS NULL OR valid_to >= valid_from`)
- **Indexes:** `pk_accreditations`, `ix_accreditations_hospital_id`, `ix_accreditations_source_id`

### 7. `medical_services` (`app/models/medical_service.py`)
- **Columns & Types:** `service_id` (`TEXT`, NOT NULL), `service_type` (`VARCHAR(64)`, NOT NULL), `category` (`VARCHAR(100)`, NOT NULL), `service_name` (`TEXT`, NOT NULL), `patient_guide` (`TEXT`, NOT NULL), `source_id` (`TEXT`, NOT NULL)
- **PK:** `pk_medical_services (service_id)`
- **FKs:** `source_id -> sources.source_id` (`ON DELETE RESTRICT`)
- **Unique:** `uq_medical_services_service_name (service_name)`
- **Indexes:** `pk_medical_services`, `uq_medical_services_service_name`, `ix_medical_services_service_type`, `ix_medical_services_category`, `ix_medical_services_source_id`

### 8. `diagnostic_prices` (`app/models/diagnostic_price.py`)
- **Columns & Types:** `diagnostic_id` (`TEXT`, NOT NULL), `service_id` (`TEXT`, NOT NULL), `price` (`NUMERIC(12,2)`, NULL), `currency` (`VARCHAR(8)`, NOT NULL), `price_type` (`VARCHAR(64)`, NOT NULL), `is_price_missing` (`BOOLEAN`, NOT NULL), `remarks` (`TEXT`, NULL), `effective_date` (`DATE`, NULL), `source_id` (`TEXT`, NOT NULL)
- **PK:** `pk_diagnostic_prices (diagnostic_id)`
- **FKs:** `service_id -> medical_services.service_id`, `source_id -> sources.source_id` (`ON DELETE RESTRICT`)
- **Unique:** `uq_diagnostic_prices_service_id (service_id)`
- **Check Constraints:** `ck_diagnostic_prices_non_negative_price`, `ck_diagnostic_prices_price_missing_consistency` (`is_price_missing = (price IS NULL)`)
- **Indexes:** `pk_diagnostic_prices`, `uq_diagnostic_prices_service_id`, `ix_diagnostic_prices_source_id`

### 9. `procedure_prices` (`app/models/procedure_price.py`)
- **Columns & Types:** `procedure_id` (`TEXT`, NOT NULL), `cghs_sr_no` (`INTEGER`, NOT NULL), `procedure_name` (`TEXT`, NOT NULL), `section` (`VARCHAR(200)`, NOT NULL), `non_nabh_rate` (`NUMERIC(12,2)`, NULL), `nabh_rate` (`NUMERIC(12,2)`, NULL), `currency` (`VARCHAR(8)`, NOT NULL), `remarks` (`TEXT`, NULL), `is_deleted_or_cross_ref` (`BOOLEAN`, NOT NULL), `reference_classification` (`VARCHAR(64)`, NOT NULL), `source_id` (`TEXT`, NOT NULL)
- **PK:** `pk_procedure_prices (procedure_id)`
- **FKs:** `source_id -> sources.source_id` (`ON DELETE RESTRICT`)
- **Unique:** `uq_procedure_prices_cghs_sr_no (cghs_sr_no)`
- **Check Constraints:** `ck_procedure_prices_positive_cghs_sr_no`, `ck_procedure_prices_non_negative_non_nabh_rate`, `ck_procedure_prices_non_negative_nabh_rate`, `ck_procedure_prices_deleted_proc_null_rates` (`(is_deleted_or_cross_ref = FALSE) OR (non_nabh_rate IS NULL AND nabh_rate IS NULL)`)
- **Indexes:** `pk_procedure_prices`, `uq_procedure_prices_cghs_sr_no`, `ix_procedure_prices_section`, `ix_procedure_prices_source_id`

### 10. `medicine_prices` (`app/models/medicine_price.py`)
- **Columns & Types:** `drug_code` (`INTEGER`, NOT NULL), `source_sr_no` (`INTEGER`, NOT NULL), `generic_name` (`TEXT`, NOT NULL), `unit_size` (`VARCHAR(128)`, NOT NULL), `mrp` (`NUMERIC(12,2)`, NOT NULL), `currency` (`VARCHAR(8)`, NOT NULL), `is_zero_mrp` (`BOOLEAN`, NOT NULL), `price_classification` (`VARCHAR(64)`, NOT NULL), `source_id` (`TEXT`, NOT NULL)
- **PK:** `pk_medicine_prices (drug_code)`
- **FKs:** `source_id -> sources.source_id` (`ON DELETE RESTRICT`)
- **Unique:** `uq_medicine_prices_source_sr_no (source_sr_no)`
- **Check Constraints:** `ck_medicine_prices_positive_drug_code`, `ck_medicine_prices_positive_source_sr_no`, `ck_medicine_prices_non_negative_mrp`, `ck_medicine_prices_zero_mrp_consistency` (`is_zero_mrp = (mrp = 0)`)
- **Indexes:** `pk_medicine_prices`, `uq_medicine_prices_source_sr_no`, `ix_medicine_prices_generic_name`, `ix_medicine_prices_source_id`

---

## 9. RLS & Access Policies

- **Row Level Security (`pg_class.relrowsecurity`):** Enabled (`True`) on **all 10 application tables** (`sources`, `hospitals`, `facility_locations`, `doctors`, `doctor_hospital_affiliations`, `accreditations`, `medical_services`, `diagnostic_prices`, `procedure_prices`, `medicine_prices`).
- **Policies (`pg_policies`):** `0` policies in `public` (no anonymous or authenticated Data API read/write policies).
- **Grants (`information_schema.role_table_grants`):** `0` grants to `PUBLIC`, `anon`, or `authenticated` across all 10 application tables (explicitly revoked in migration `997ac06909fa`).
- *(Note: `alembic_version` is Alembic's internal revision table, has `relrowsecurity=False`, and retains Supabase's default schema DDL-only privileges `REFERENCES`, `TRIGGER`, `TRUNCATE` — no `SELECT`/`INSERT`/`UPDATE`/`DELETE` grants for `anon`/`authenticated`.)*

---

## 10. `pg_trgm` Extension Status

- **Status:** Installed and enabled via migration `997ac06909fa`.
- **Verified Metadata (`pg_extension`):** `extname='pg_trgm'`, `extversion='1.6'`, `schema='extensions'`.
- **Downgrade Safety:** `downgrade()` preserves `pg_trgm` as required. Trigram GIN indexes remain deferred to Phase 5 search optimization.

---

## 11–12. Alembic Revision & Migration Execution

- **Configuration:** `backend/alembic.ini`, `backend/alembic/env.py` (reads `DATABASE_URL` dynamically from `Settings`, supports offline `--sql` and online modes without printing credentials).
- **Revision ID:** `997ac06909fa` (`initial_schema`) — `backend/alembic/versions/997ac06909fa_initial_schema.py`
- **`alembic upgrade head` Result:** Succeeded (`Running upgrade  -> 997ac06909fa, initial_schema`).
- **`alembic current` Output:** `997ac06909fa (head)`.

---

## 13–14. Actual Supabase Table Inventory & Verification Query Results

Read-only verification against Supabase (`public` schema):

| Table Name | RLS Enabled | Row Count |
| :--- | :---: | ---: |
| `sources` | `True` | `0` |
| `hospitals` | `True` | `0` |
| `facility_locations` | `True` | `0` |
| `doctors` | `True` | `0` |
| `doctor_hospital_affiliations` | `True` | `0` |
| `accreditations` | `True` | `0` |
| `medical_services` | `True` | `0` |
| `diagnostic_prices` | `True` | `0` |
| `procedure_prices` | `True` | `0` |
| `medicine_prices` | `True` | `0` |
| `alembic_version` | `False` | `1` (`997ac06909fa`) |

All 10 dataset tables contain **0 imported rows**.

---

## 15–16. Automated & Regression Test Results

Command executed in `backend/`:
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

- **Result:** **`21 passed, 1 warning in 3.30s`** (exit code `0`)
  - **`tests/test_health.py` (`10` tests — Phase 1 retained + Phase 2 readiness):** App startup, `/health` connected `200`, `/health` disconnected sanitized `503`, `/health/live` `200`, Swagger `/docs`, OpenAPI `/openapi.json`, structured `404`, isolated `422`, isolated sanitized `500`, CORS allow/deny — **all passed**.
  - **`tests/test_database.py` (`6` tests):** `DATABASE_URL` normalization & secret redaction, missing URL `RuntimeError`, `get_db()` close on success, `get_db()` rollback+close on error, `check_database_connectivity()` `SELECT 1` & `OperationalError` handling — **all passed**.
  - **`tests/test_models.py` (`5` tests):** 10-table metadata registration, dynamic column parity against all 10 CSV headers inside `Arogyaone_Final_Dataset.zip`, `RESTRICT` FK rules, constraints & B-tree indexes, Alembic single head `997ac06909fa` — **all passed**.

---

## 17. Discrepancies & Findings Documented

1. **Phase 0 Audit Row-Count Total Discrepancy (`5,090` vs `5,254`):** Direct inspection of `Arogyaone_Final_Dataset.zip` confirmed exact row counts per CSV: `hospitals` (`233`), `doctors` (`156`), `doctor_hospital_affiliations` (`0`), `medical_services` (`159`), `diagnostic_prices` (`159`), `procedure_prices` (`1,856`), `medicine_prices` (`2,453`), `accreditations` (`0`), `facility_locations` (`233`), `sources` (`5`). Their true sum is **`5,254`**, not `5,090` as misstated in the Phase 0 summary prose (`5,254 - 5,090 = 164`, matching `159` `medical_services` + `5` `sources`). Neither total is hardcoded in database constraints or tests.
2. **Phase 0 Derived Column Omitted:** Phase 0 suggested a derived `current_specialty_codes` array column on `hospitals`. Per Phase 2 rules, only the exact 16 CSV columns were created; raw pipe-delimited specialty strings are preserved intact.
3. **`config.py` `.env` Resolution Fix:** Updated `Settings.model_config` to resolve `backend/.env` by absolute path (`BACKEND_DIR / ".env"`) in addition to CWD `.env`, ensuring scripts/servers work regardless of working directory.

---

## 18. Exact Prerequisites for Phase 3 (CSV Dataset Ingestion)

1. User approval of Phase 2 report to begin Phase 3.
2. Idempotent ingestion script reading directly from `Dataset/Arogyaone_Final_Dataset.zip` in FK dependency order (`sources` -> `hospitals`/`doctors`/`medical_services` -> `facility_locations`/`diagnostic_prices`/`procedure_prices`/`medicine_prices`), leaving `doctor_hospital_affiliations` and `accreditations` at `0` rows.
3. Strict preservation of `NULL` values (`DIAG_0042`, 28 deleted/cross-ref CGHS rows, `facility_locations` geo fields, `submitted_date`/`status_updated_date`, `registration_year`, `source_note`), boolean flags (`is_zero_mrp`, `is_price_missing`, `is_deleted_or_cross_ref`), and `TEXT` phone formatting.
