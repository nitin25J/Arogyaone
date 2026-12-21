# AROGYAONE — PHASE 3: DATASET INGESTION & DATABASE RECONCILIATION REPORT

**Date:** 2026-12-21  
**Project Root:** `D:\PROGRAMING FILE\Arogyaone`  
**Archive:** `Dataset\Arogyaone_Final_Dataset.zip` (preserved unmodified)  
**Machine-Readable Report:** `reports/phase_3/ingestion_reconciliation.json`  
**Phase Status:** **Complete — `5,254` records imported and row-level reconciled (`0` mismatches, `0` failed records)**

---

## 1. Archive Inventory

Discovered all `10` required CSV files dynamically by basename inside `Arogyaone_Final_Dataset.zip` (1 exact match each, valid UTF-8, `has_utf8_bom: false`):

| # | Table | Archive Path | Size (Bytes) | Columns |
| :-: | :--- | :--- | ---: | ---: |
| 1 | `sources` | `Arogyaone_Final_Dataset/sources.csv` | 603 | 6 |
| 2 | `hospitals` | `Arogyaone_Final_Dataset/hospitals.csv` | 40,875 | 16 |
| 3 | `doctors` | `Arogyaone_Final_Dataset/doctors.csv` | 24,218 | 9 |
| 4 | `medical_services` | `Arogyaone_Final_Dataset/medical_services.csv` | 19,435 | 6 |
| 5 | `facility_locations` | `Arogyaone_Final_Dataset/facility_locations.csv` | 12,767 | 9 |
| 6 | `diagnostic_prices` | `Arogyaone_Final_Dataset/diagnostic_prices.csv` | 13,272 | 9 |
| 7 | `procedure_prices` | `Arogyaone_Final_Dataset/procedure_prices.csv` | 279,613 | 11 |
| 8 | `medicine_prices` | `Arogyaone_Final_Dataset/medicine_prices.csv` | 275,750 | 9 |
| 9 | `doctor_hospital_affiliations` | `Arogyaone_Final_Dataset/doctor_hospital_affiliations.csv` | 87 | 6 |
| 10 | `accreditations` | `Arogyaone_Final_Dataset/accreditations.csv` | 120 | 8 |

---

## 2. Pre-Ingestion Validation & Dry-Run Results

Executed `python -m scripts.import_dataset --dry-run` in `backend/`:
- **Files Validated:** `10 / 10`
- **Column & Header Parity:** Exact match against all 10 SQLAlchemy ORM models (`0` duplicate columns, `0` missing/extra headers).
- **Strict Parsing:** Explicit conversion for strings, integers, fixed-point `Decimal` (`NUMERIC(12,2)` / `NUMERIC(9,6)`), ISO dates, booleans (`true`/`false`), and empty-string -> SQL `NULL`.
- **Pre-Ingestion Warnings:** `[]` (`0` warnings).
- **Dry-Run Status:** `"validated"` (`database_modified: false`, dynamic `intended_total_inserts: 5254`).

---

## 3–5. CSV Row Counts & PostgreSQL Insertion Summary

Executed `python -m scripts.import_dataset --apply` inside a single atomic SQLAlchemy transaction in FK dependency order (`chunk_size = 500`, `database_modified: true`):

| Ingestion Order | Table | CSV Rows | Inserted Rows | DB Rows Post-Import |
| :-: | :--- | ---: | ---: | ---: |
| 1 | `sources` | 5 | 5 | 5 |
| 2 | `hospitals` | 233 | 233 | 233 |
| 3 | `doctors` | 156 | 156 | 156 |
| 4 | `medical_services` | 159 | 159 | 159 |
| 5 | `facility_locations` | 233 | 233 | 233 |
| 6 | `diagnostic_prices` | 159 | 159 | 159 |
| 7 | `procedure_prices` | 1,856 | 1,856 | 1,856 |
| 8 | `medicine_prices` | 2,453 | 2,453 | 2,453 |
| 9 | `doctor_hospital_affiliations` | 0 | 0 | 0 |
| 10 | `accreditations` | 0 | 0 | 0 |
| — | **Combined Total** | **5,254** | **5,254** | **5,254** |

Safe rerun verified by executing `python -m scripts.import_dataset --apply` a second time: returned `"status": "already_imported_reconciled"`, `"database_modified": false`, `"inserted_total": 0`.

---

## 6–7. Primary-Key Uniqueness & Foreign-Key Validation

- **Primary Keys:** `0` duplicates across all 10 tables in CSV pre-check and `0` missing/extra PKs in PostgreSQL (`missing_pk_count: 0`, `extra_pk_count: 0` on every table).
- **SQL Left-Join Orphan Checks (`fk_orphans`):**
  - `hospitals.source_id -> sources.source_id`: **`0` orphans**
  - `facility_locations.hospital_id -> hospitals.hospital_id`: **`0` orphans**
  - `doctors.source_id -> sources.source_id`: **`0` orphans**
  - `medical_services.source_id -> sources.source_id`: **`0` orphans**
  - `diagnostic_prices.service_id -> medical_services.service_id`: **`0` orphans**
  - `procedure_prices.source_id -> sources.source_id`: **`0` orphans**
  - `medicine_prices.source_id -> sources.source_id`: **`0` orphans**

---

## 8–11. Critical Data & NULL Preservation Checks

Queried directly from live Supabase PostgreSQL after commit:

| Preservation Rule Verified | Observed DB Count | Status |
| :--- | ---: | :--- |
| Missing diagnostic price (`DIAG_0042`, `price IS NULL AND is_price_missing = TRUE`) | `1` | Preserved (`NULL`) |
| Deleted/cross-ref CGHS procedures (`is_deleted_or_cross_ref = TRUE`, rates `IS NULL`) | `28` | Preserved (`NULL`) |
| Zero-MRP PMBI medicines (`is_zero_mrp = TRUE AND mrp = 0.00`) | `353` | Preserved (flagged, not free) |
| Facility locations with NULL `address`, `pin_code`, `latitude`, `longitude` | `233` | Preserved (`NULL`) |
| Doctors with NULL `registration_year` | `16` | Preserved (`NULL`) |
| Hospitals with NULL `submitted_date` and `status_updated_date` | `233` | Preserved (`NULL`) |
| `doctor_hospital_affiliations` row count | `0` | Preserved empty |
| `accreditations` row count | `0` | Preserved empty |

---

## 12–14. Row-Level Reconciliation, Failures & Discrepancies

- **Row-Level Comparison (`reconcile_database`):** Every record in all 10 Supabase PostgreSQL tables was compared field-by-field (`Decimal`, `date`, `bool`, `int`, `str`, `None`) against the parsed CSV records:
  - `mismatched_row_count`: **`0`** across all 10 tables
  - `is_reconciled`: **`True`** (`csv_total_records: 5254`, `db_total_records: 5254`)
- **Failed Record Count:** **`0`**
- **Warnings / Discrepancies:** **`0`** discrepancies between archive and PostgreSQL database; RLS remains enabled on all 10 tables with no public Data API policies.

---

## 15. Automated Test & Regression Results

Command executed in `backend/`:
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

- **Result:** **`27 passed, 1 warning in 5.33s`**
  - `tests/test_health.py` (`10` passed — Phase 1 & 2 regression)
  - `tests/test_database.py` (`6` passed — Phase 2 regression)
  - `tests/test_models.py` (`5` passed — Phase 2 regression)
  - `tests/test_ingestion.py` (`6` passed — Phase 3 ZIP discovery, header/PK/FK/flag validation, strict parsers, dry-run on real archive, atomic apply, NULL/zero-MRP preservation, safe rerun, partial DB abort)

---

## Final Ingestion Verdict

**INGESTION COMPLETE & RECONCILED (`5,254 / 5,254` records verified row-for-row).**

### Next-Phase Prerequisites (Phase 4 — Core Read APIs & Domain Services)

1. User approval of Phase 3 report to begin Phase 4.
2. Implement Pydantic v2 response schemas and FastAPI read routers (`/api/v1/sources`, `/api/v1/facilities`, `/api/v1/professionals`, `/api/v1/services`, `/api/v1/diagnostic-prices`, `/api/v1/procedure-prices`, `/api/v1/medicines`, `/api/v1/meta/summary`) adhering to `API_CONTRACT_DRAFT.md`.
3. Enforce API-layer safeguards: `is_zero_mrp` non-free notices, `NULL` price/coordinate handling, and `affiliations_available: false` / `accreditations_available: false`.
