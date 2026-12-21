# AROGYAONE — PHASE 5: ADVANCED SEARCH & FILTERING REPORT

**Date:** 2026-12-21  
**Project Root:** `D:\PROGRAMING FILE\Arogyaone`  
**Runtime:** Python `3.13.15` (`backend/.venv`)  
**Active Alembic Revision:** `1160783d8305` (`add_pg_trgm_search_indexes`)  
**Phase Status:** **Complete (`8` GIN trigram indexes migrated, reusable search engine + `/api/v1/search/suggestions` live, `40/40` tests passing)**

---

## 1. Pre-Implementation Audit Summary

Documented in [PHASE_5_PRE_IMPLEMENTATION_AUDIT.md](PHASE_5_PRE_IMPLEMENTATION_AUDIT.md):
- Inspected all Phase 4 service/router modules, `pg_indexes`, and Alembic revision `997ac06909fa`.
- Verified `pg_trgm` `1.6` is enabled in schema **`extensions`** (`SHOW search_path` -> `public, extensions`; operator class `extensions.gin_trgm_ops`; functions `extensions.similarity(text, text)` and `extensions.word_similarity(text, text)`).
- Identified that Phase 4 used single-column `ILIKE` without relevance ordering, typo tolerance, or suggestions.

---

## 2. Files Created & Modified

- **Reports & Docs:**
  - `reports/phase_5/PHASE_5_PRE_IMPLEMENTATION_AUDIT.md`
  - `reports/phase_5/PHASE_5_ADVANCED_SEARCH_REPORT.md`
  - `documentation/API_CONTRACT_V1.md` (updated with relevance search & suggestions endpoint)
- **Database Migration & Models:**
  - `backend/alembic/versions/1160783d8305_add_pg_trgm_search_indexes.py`
  - Updated `__table_args__` in `backend/app/models/{hospital,doctor,medical_service,procedure_price,medicine_price}.py`
- **Search Engine & Suggestions:**
  - `backend/app/services/search_engine.py`
  - `backend/app/schemas/search.py`
  - `backend/app/services/suggestions_service.py`
  - `backend/app/api/v1/endpoints/search.py`
  - `backend/app/api/v1/router.py`
- **Enhanced Phase 4 Services & Endpoints (Backward Compatible):**
  - `backend/app/services/{facilities,professionals,services,diagnostic_prices,procedure_prices,medicines,sources}_service.py`
  - `backend/app/api/v1/endpoints/{facilities,professionals,services,diagnostic_prices,procedure_prices,medicines,sources}.py`
- **Tests:**
  - `backend/tests/test_search.py`
  - Updated `backend/tests/test_models.py` (single head `1160783d8305`)

---

## 3. Search Strategy & Ranking Logic (`app/services/search_engine.py`)

Every searchable endpoint normalizes `q` via `normalize_search_query()` (collapsing whitespace; empty/whitespace-only becomes `None`) and applies a 4-tier numeric relevance score:

| Tier | Match Rule | Score |
| :-: | :--- | :---: |
| 1 | Exact case-insensitive match on primary column (`lower(col) = lower(q)`) | `100.0` |
| 2 | Prefix match on primary column (`col ILIKE 'q%'`) | `80.0` |
| 3 | Substring match on primary column (`col ILIKE '%q%'`) | `60.0` |
| 4a | Exact match on secondary searchable columns (e.g., `district`, `section`, `unit_size`) | `50.0` |
| 4b | Substring match on secondary searchable columns | `30.0` |
| 5 | Fuzzy `pg_trgm` match on primary column (`len(q) >= 3`, PostgreSQL only) | `10.0 + 10.0 * max(similarity, word_similarity)` (`(10, 20]`) |
| 6 | Fuzzy `pg_trgm` match on secondary GIN-indexed columns (`len(q) >= 3`, PostgreSQL only) | `5.0 + 5.0 * max(similarity, word_similarity)` (`(5, 10]`) |

Deterministic tie-breaking (`order_by(desc(relevance), asc(tie_col), asc(pk_col))`) guarantees consistent pagination. When `sort_by` is omitted and `q` is provided, relevance ranking is used by default; when `sort_by` is explicitly specified (e.g., `mrp`, `nabh_rate`), the requested column orders results with relevance as tie-breaker.

---

## 4. Similarity Thresholds & Rationale

- **`MIN_FUZZY_QUERY_LENGTH = 3`:** Disables `pg_trgm` fuzzy operators for 1–2 character queries (e.g., `"CT"`), preventing noisy trigram false positives while still allowing exact/prefix/substring `ILIKE` matching.
- **`SIMILARITY_THRESHOLD = 0.30` (`pg_trgm.similarity_threshold`):** Standard PostgreSQL trigram threshold for short full-string comparisons (`"vitmin d"` -> `VITAMIN D` = `0.583`, `"zoy khan"` -> `Zoya Khan` = `0.727`).
- **`WORD_SIMILARITY_THRESHOLD = 0.48` (`pg_trgm.word_similarity_threshold`):** Calibrated empirically against live data because multi-word drug/procedure/hospital strings (e.g., `"Aceclofenac 100mg and Paracetamol 325mg Tablets"`) score low on full-string `similarity()` (`0.191` for `"paracetaml"`) but high on `word_similarity()` (`0.818` for `"paracetaml"`, `0.500` for `"bhpal"` in `"Jay Prakash District Hospital Bhopal"`, `0.833` for `"dengu"` in `"DENGUE"`). Scoped per transaction via `SET LOCAL`.

---

## 5. Indexes & Alembic Migration (`1160783d8305`)

Created `8` `GIN` trigram indexes using `extensions.gin_trgm_ops` (with safe `downgrade()` dropping only these indexes and preserving `pg_trgm`):

1. `ix_hospitals_hospital_name_trgm` on `hospitals(hospital_name)`
2. `ix_doctors_doctor_name_trgm` on `doctors(doctor_name)`
3. `ix_doctors_registering_council_trgm` on `doctors(registering_council)`
4. `ix_medical_services_service_name_trgm` on `medical_services(service_name)`
5. `ix_procedure_prices_procedure_name_trgm` on `procedure_prices(procedure_name)`
6. `ix_procedure_prices_section_trgm` on `procedure_prices(section)`
7. `ix_medicine_prices_generic_name_trgm` on `medicine_prices(generic_name)`
8. `ix_medicine_prices_unit_size_trgm` on `medicine_prices(unit_size)`

Low-cardinality columns (`state`, `hospital_type`, `empanelment_type`, `doctor_category`, `service_type`) were intentionally excluded from GIN indexing.

---

## 6. Query-Plan (`EXPLAIN ANALYZE`) & Performance Findings

Measured directly on live Supabase PostgreSQL (`17.12`):

| Query | Matches | PG Exec Time (Default Plan) | Default Planner Node | With `enable_seqscan=off` | HTTP RTT (Local -> Tokyo Supabase) |
| :--- | ---: | ---: | :--- | :--- | ---: |
| `facilities` (`q='aiims bhpal'`) | 1 | `2.739 ms` | `Seq Scan on hospitals` (7 buffers) | `Seq Scan` (OR over unindexed `district`) | `1,277.4 ms` |
| `professionals` (`q='zoy khan'`) | 16 | `1.086 ms` | `Seq Scan on doctors` (4 buffers) | `Bitmap Index Scan on ix_doctors_doctor_name_trgm` (`0.02–0.20 ms`) | `1,816.6 ms` |
| `services` (`q='vitmin d'`) | 3 | `1.125 ms` | `Seq Scan on medical_services` (3 buffers) | `Bitmap Index Scan on ix_medical_services_service_name_trgm` (`0.01–0.02 ms`) | `1,593.4 ms` |
| `diagnostic_prices` (`q='dengu'`) | 1 | `1.095 ms` | `Hash Join` + `Seq Scan` (6 buffers) | `Index Scan` on `pk_medical_services` + `uq_diagnostic_prices_service_id` | `1,140.2 ms` |
| `procedure_prices` (`q='serm iron'`) | 4 | `25.152 ms` | `Seq Scan on procedure_prices` (42 buffers) | `Bitmap Index Scan on ix_procedure_prices_procedure_name_trgm` (`0.07–0.12 ms`) | `1,475.5 ms` |
| `medicine_prices` (`q='paracetaml'`) | 45 | `40.752 ms` | `Seq Scan on medicine_prices` (42 buffers) | `Bitmap Index Scan on ix_medicine_prices_generic_name_trgm` (`0.06–0.13 ms`) | `1,197.9 ms` |
| `suggestions` (`q='paracetaml'`) | 5 | — | Multi-table top-N queries | — | `3,051.2 ms` |

**Honest Bottleneck Analysis:**
1. At the current dataset size (`156`–`2,453` rows, `3`–`42` 8KB heap pages), PostgreSQL's planner intentionally chooses `Seq Scan` over `Bitmap Index Scan` because scanning 42 sequential pages (`1.1–40.8 ms`) is cheaper than bitmap setup + heap recheck. Testing with `enable_seqscan = off` confirms the `gin_trgm_ops` indexes are valid and match our `ILIKE`, `%`, and `%>` operators (`0.01–0.20 ms` index scan time) as data scales.
2. Total HTTP response latency (`1.1–3.0 s` locally) is dominated (>95%) by cross-region network round-trips from local Windows to Supabase Tokyo (`ap-northeast-1`), amplified by sequential round-trips (`SET LOCAL` + `COUNT(*)` + `SELECT`). Co-locating Render with Supabase in `ap-northeast-1` / `ap-south-1` removes this network bottleneck.

---

## 7–8. New Endpoint & OpenAPI Verification

- **Added:** `GET /api/v1/search/suggestions` (`app/api/v1/endpoints/search.py`)
  - Parameters: `q`, repeatable `entity_type` (`facility`, `professional`, `service`, `procedure`, `medicine`), `limit` (`1`–`25`, default `10`).
  - Example: `GET /api/v1/search/suggestions?q=bhopal&limit=5` -> returns `BHOPAL CARE HOSPITAL` (`prefix`), `BHOPAL MEMORIAL HOSPITAL AND RESEARCH CENTRE BHOPAL` (`prefix`), `AIIMS Bhopal` (`substring`).
  - Example: `GET /api/v1/search/suggestions?q=CT&limit=5` -> returns `CT ABDOMEN TRIPLE PHASE` (`service`, `prefix`), `CT Angio-Neck Vessels` (`procedure`, `prefix`), etc.
- **OpenAPI Verification:** `GET /openapi.json` includes `/api/v1/search/suggestions` (`19` total documented paths).

---

## 9–10. Automated Tests & Regression Results

Command executed in `backend/`:
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
- **Result:** **`40 passed, 1 warning in 5.03s`**
  - `tests/test_search.py`: `5` passed (normalization, short-query guard, Postgres `pg_trgm` SQL generation, Exact > Prefix > Substring > Secondary ranking, empty/whitespace/short/no-result/SQLi inputs, domain filters + NULLs + zero-MRP + duplicate procedures, suggestions limits/dedup/entity filtering).
  - `tests/test_api_v1.py` (`8`), `tests/test_health.py` (`10`), `tests/test_database.py` (`6`), `tests/test_models.py` (`5`), `tests/test_ingestion.py` (`6`) — **all Phase 1–4 regression tests passed**.

---

## 11–12. Known Limitations & Data Integrity Confirmation

- **Limitations:** No hospital coordinates/addresses (`0/233`), no doctor-hospital affiliations (`0` rows), no accreditations (`0` rows), and no human-readable dictionary for opaque PMJAY specialty codes (`M1`, `S1`, etc. are not fuzzy-matched).
- **Data Integrity Confirmed:** Original ZIP archive (`Dataset/Arogyaone_Final_Dataset.zip`) and all `5,254` imported Supabase PostgreSQL records remain completely unmodified (no test records inserted into production Supabase).
