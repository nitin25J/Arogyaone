# AROGYAONE — PHASE 5: PRE-IMPLEMENTATION AUDIT

**Date:** 2026-12-21  
**Project Root:** `D:\PROGRAMING FILE\Arogyaone`  
**Current Alembic Revision:** `997ac06909fa` (`initial_schema`)  
**Audit Scope:** Phase 4 search implementation, PostgreSQL schema/indexes, `pg_trgm` verification, and Phase 5 design plan.

---

## 1. Phase 4 Implementation Review

### 1.1 Existing Search Behavior (`q` Parameter)

| Domain / Service | Endpoint(s) | Current `q` Behavior | Sorting & Pagination | Identified Gaps |
| :--- | :--- | :--- | :--- | :--- |
| **Facilities** (`facilities_service.py`) | `GET /api/v1/facilities` | `Hospital.hospital_name.ilike('%q%')` | `hospital_name`, `district`, `source_serial_no` + `hospital_id`; SQL `LIMIT/OFFSET` | No typo tolerance; `q` does not match `district`, `state`, `hospital_type`, or `empanelment_type`; no relevance ranking. |
| **Professionals** (`professionals_service.py`) | `GET /api/v1/professionals` | `doctor_name.ilike('%q%') OR registration_number.ilike('%q%')` | Fixed `doctor_name ASC, doctor_id ASC`; SQL `LIMIT/OFFSET` | No typo tolerance; `q` does not match `registering_council` or `doctor_category`; no relevance ranking. |
| **Medical Services** (`services_service.py`) | `GET /api/v1/services` | `service_name.ilike('%q%') OR patient_guide.ilike('%q%')` | Fixed `service_id ASC`; SQL `LIMIT/OFFSET` | No typo tolerance; `q` does not match `service_type` or `category`; no relevance ranking. |
| **Diagnostic Prices** (`diagnostic_prices_service.py`) | `GET /api/v1/diagnostic-prices` | `MedicalService.service_name.ilike('%q%')` | `diagnostic_id`, `price` (`.nullslast()`), `service_name`; SQL `LIMIT/OFFSET` | No typo tolerance; `q` does not cover `service_type` or `category`; no relevance ranking. |
| **Procedure Prices** (`procedure_prices_service.py`) | `GET /api/v1/procedure-prices` | `ProcedurePrice.procedure_name.ilike('%q%')` | `cghs_sr_no`, `non_nabh_rate`, `nabh_rate`, `procedure_name` (`.nullslast()`); SQL `LIMIT/OFFSET` | No typo tolerance; `q` does not match `section`; no relevance ranking. |
| **Medicines** (`medicines_service.py`) | `GET /api/v1/medicines` | `MedicinePrice.generic_name.ilike('%q%')` | `source_sr_no`, `mrp`, `generic_name`, `drug_code`; SQL `LIMIT/OFFSET` | No typo tolerance; `q` does not match `unit_size`; no relevance ranking. |
| **Sources** (`sources_service.py`) | `GET /api/v1/sources` | No `q` parameter currently | `source_id ASC` (5 records) | Add optional `q` filter (`source_id`, `source_name`, `source_type`) without breaking zero-arg calls. |
| **Suggestions** | *(Not implemented)* | — | — | Need `GET /api/v1/search/suggestions` backed by actual DB rows. |

### 1.2 Pagination, Sessions & Error Handling Review
- **Sessions:** Synchronous `Session` via `get_db()` (`app/db/dependencies.py`) paired with synchronous FastAPI `def` routes.
- **Pagination:** `page >= 1`, `1 <= page_size <= 100`, `build_pagination_meta()` computes `total_pages`, `has_next`, `has_prev`.
- **Error Handling:** `AppException` (`400 BAD_REQUEST`, `404 RESOURCE_NOT_FOUND`), `RequestValidationError` (`422 VALIDATION_ERROR`), `SQLAlchemyError` (`503 DATABASE_UNAVAILABLE`).

---

## 2. Live PostgreSQL Schema, `pg_trgm` & Index Inspection

Inspected live Supabase PostgreSQL (`PostgreSQL 17.12`) read-only:

- **`SHOW search_path`:** `public, extensions`
- **`pg_trgm` Extension (`pg_extension`):** Enabled, version **`1.6`**, installed in schema **`extensions`**.
- **Verified Functions (`pg_proc`):** `extensions.similarity(text, text)`, `extensions.word_similarity(text, text)`, `extensions.show_limit()` (current default `0.3`), `extensions.set_limit(real)`.
- **Verified Operator Class (`pg_opclass`):** `extensions.gin_trgm_ops` (`gin`).
- **Existing Indexes (`pg_indexes` on `public`):** `41` B-tree indexes across the 10 tables (PKs, unique constraints, and B-tree filter/FK indexes from migration `997ac06909fa`). **Zero GIN trigram indexes currently exist.**

---

## 3. Proposed Phase 5 Changes

### 3.1 Reusable Search & Ranking Layer (`app/utils/search.py` / `app/services/search_engine.py`)
1. **Input Normalization:** Strip whitespace; treat empty or whitespace-only `q` as no search filter (`None`), preserving default sort behavior.
2. **4-Tier Relevance Strategy (PostgreSQL `pg_trgm` + Standard SQL):**
   - **Tier 4 (Score `4.0`, highest):** Case-insensitive **exact** match on primary label (`lower(col) = lower(:q)`).
   - **Tier 3 (Score `3.0`):** Case-insensitive **prefix** match (`col ILIKE ':q%'`).
   - **Tier 2 (Score `2.0`):** Case-insensitive **substring** match (`col ILIKE '%:q%'`) across primary or secondary searchable fields (weighted so primary-field match outranks secondary-field match).
   - **Tier 1 (Score `0.0 < s < 1.0`):** **Fuzzy trigram similarity** match (`extensions.similarity(col, :q) >= 0.3` / `extensions.word_similarity(:q, col) >= 0.45`) **enabled only when `len(q_clean) >= 3`** (avoiding noisy trigram matches on 1–2 character queries).
3. **Dialect Portability:** Detect `db.bind.dialect.name == "postgresql"` vs `"sqlite"` so unit tests running on SQLite execute deterministic exact/prefix/substring matching cleanly, while PostgreSQL executes full `pg_trgm` GIN-accelerated matching and ranking.
4. **Deterministic Tie-Breaking & Compatibility:**
   - When `q` is provided and the caller leaves `sort_by` at its default (or does not pass an explicit `sort_by`), order by `(relevance_score DESC, secondary_tiebreaker ASC, pk ASC)` so strongest matches surface first deterministically.
   - If the caller explicitly passes `sort_by` (e.g., `sort_by=mrp` or `sort_by=nabh_rate`), honor the caller's explicit sort while still filtering by the expanded exact/prefix/substring/fuzzy `WHERE` clause (or document `sort_by=relevance` option). Even better: let's inspect whether `sort_by` has a default — if `q` is passed and `sort_by` is NOT explicitly overridden (or default `relevance` when `q` is set), wait: let's check Section 3 & Section 7 carefully!
     - Section 3: "Use relevance ranking so stronger matches appear before weaker matches... Exact and prefix matches must not be pushed below weak fuzzy matches."
     - Section 7: "Do not remove: Existing filters. Pagination parameters. Sorting options."
     - Solution: Add `"relevance"` as a valid `sort_by` option (or when `sort_by` is omitted/`None` and `q` is present, default to relevance ranking; when `sort_by` is explicitly passed by the client, e.g. `sort_by=mrp`, sort by `mrp` with relevance as secondary tie-breaker!). That satisfies BOTH relevance-by-default when searching AND full backward compatibility with explicit `sort_by`!

### 3.2 Selected `pg_trgm` GIN Indexes (Alembic Migration)
Add targeted `GIN` indexes using `extensions.gin_trgm_ops` on high-value searchable text columns:
- `hospitals`: `hospital_name`, `district` (`ix_hospitals_hospital_name_trgm`, `ix_hospitals_district_trgm`)
- `doctors`: `doctor_name`, `registering_council`, `registration_number` (`ix_doctors_doctor_name_trgm`, `ix_doctors_registering_council_trgm`, `ix_doctors_registration_number_trgm`)
- `medical_services`: `service_name`, `category` (`ix_medical_services_service_name_trgm`, `ix_medical_services_category_trgm`)
- `procedure_prices`: `procedure_name`, `section` (`ix_procedure_prices_procedure_name_trgm`, `ix_procedure_prices_section_trgm`)
- `medicine_prices`: `generic_name`, `unit_size` (`ix_medicine_prices_generic_name_trgm`, `ix_medicine_prices_unit_size_trgm`)

*(Verify index usage with `EXPLAIN ANALYZE` on Supabase after migration; keep `downgrade()` safe by dropping only these indexes without dropping `pg_trgm`.)*

### 3.3 New Endpoint: `GET /api/v1/search/suggestions`
- Query parameters: `q` (`str | None`), `entity_type` (`list[Literal["facility", "professional", "service", "procedure", "medicine"]] | None`), `limit` (`int = 10, ge=1, le=25`).
- Returns deduplicated `(entity_type, entity_id, label, subtitle, source_id)` suggestions drawn strictly from PostgreSQL, ranked by exact/prefix/substring/fuzzy relevance, returning `items: []` for empty/short/unmatched queries.

---

## 4. Risks & Mitigations

| Risk | Mitigation |
| :--- | :--- |
| **PostgreSQL `pg_trgm` functions/operators not in `public`** | Qualify with `extensions.similarity(...)`, `extensions.word_similarity(...)`, `OPERATOR(extensions.%)`, and `extensions.gin_trgm_ops`. |
| **Small tables (`156`–`233` rows) choosing `Seq Scan` over GIN** | Measure actual `EXPLAIN ANALYZE` honestly on all tables (including `1,856` procedures and `2,453` medicines) and verify GIN index eligibility. |
| **Short 1–2 char queries returning noisy trigrams** | Disable fuzzy trigram matching when `len(cleaned_q) < 3`; allow exact/prefix/substring only for short queries (and require `len >= 2` for suggestions). |
| **SQLite unit tests lacking `pg_trgm`** | Abstract dialect-aware expression builder in `app/services/search_engine.py` so unit tests run cleanly on SQLite while live PostgreSQL queries are verified directly against Supabase. |
