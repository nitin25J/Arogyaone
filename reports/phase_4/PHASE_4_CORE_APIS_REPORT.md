# AROGYAONE — PHASE 4: CORE HEALTHCARE REST APIs REPORT

**Date:** 2026-12-21  
**Project Root:** `D:\PROGRAMING FILE\Arogyaone`  
**Runtime:** Python `3.13.15` (`backend/.venv`)  
**Phase Status:** **Complete (`16` new `/api/v1` endpoints + `2` health endpoints live against Supabase PostgreSQL; `35/35` Pytest checks passed)**

---

## 1. All Endpoints Created

| Method | Path | Module | Purpose |
| :---: | :--- | :--- | :--- |
| `GET` | `/api/v1/facilities` | `facilities.py` | Paginated MP hospital search & multi-filter discovery |
| `GET` | `/api/v1/facilities/facets` | `facilities.py` | Dynamic filter dropdown values from PostgreSQL |
| `GET` | `/api/v1/facilities/{hospital_id}` | `facilities.py` | Full hospital detail with location, empty links & source |
| `GET` | `/api/v1/professionals` | `professionals.py` | ABDM healthcare professional search across 6 categories |
| `GET` | `/api/v1/professionals/{doctor_id}` | `professionals.py` | Single professional detail with source & unlinked flags |
| `GET` | `/api/v1/services` | `services.py` | Laboratory & radiology service catalog with embedded price |
| `GET` | `/api/v1/services/{service_id}` | `services.py` | Single medical service detail with reference price & source |
| `GET` | `/api/v1/diagnostic-prices` | `diagnostic_prices.py` | Diagnostic reference tariffs joined with services |
| `GET` | `/api/v1/diagnostic-prices/{diagnostic_id}` | `diagnostic_prices.py` | Single diagnostic reference price detail |
| `GET` | `/api/v1/procedure-prices` | `procedure_prices.py` | CGHS Bhopal reference procedure tariffs (NABH / Non-NABH) |
| `GET` | `/api/v1/procedure-prices/{procedure_id}` | `procedure_prices.py` | Single CGHS procedure reference tariff detail |
| `GET` | `/api/v1/medicines` | `medicines.py` | PMBI generic medicine MRP search (`is_zero_mrp` flagged) |
| `GET` | `/api/v1/medicines/{drug_code}` | `medicines.py` | Single PMBI medicine detail by integer `drug_code` |
| `GET` | `/api/v1/sources` | `sources.py` | All 5 provenance sources with dynamic table counts |
| `GET` | `/api/v1/sources/{source_id}` | `sources.py` | Single provenance source with live record breakdown |
| `GET` | `/api/v1/meta/summary` | `metadata.py` | Dynamic dataset counts and geographic/feature coverage |

*(Plus existing `/health` and `/health/live` in `health.py`.)*

---

## 2. Files Created & Modified

- **Schemas (`backend/app/schemas/`):** `common.py`, `facility.py`, `professional.py`, `service.py`, `pricing.py`, `metadata.py`
- **Utilities (`backend/app/utils/`):** `search.py` (`escape_like`, `parse_pipe_codes`), `pagination.py` (`build_pagination_meta`)
- **Services (`backend/app/services/`):** `facilities_service.py`, `professionals_service.py`, `services_service.py`, `diagnostic_prices_service.py`, `procedure_prices_service.py`, `medicines_service.py`, `sources_service.py`, `metadata_service.py`
- **Routers (`backend/app/api/v1/`):** `router.py` + `endpoints/{facilities,professionals,services,diagnostic_prices,procedure_prices,medicines,sources,metadata}.py`
- **Error Handling (`backend/app/core/exceptions.py`):** Added sanitized `SQLAlchemyError` handler (`503 DATABASE_UNAVAILABLE`).
- **Tests (`backend/tests/test_api_v1.py`):** 8 comprehensive API test functions covering all endpoints, edge cases, and error envelopes.
- **Contracts:** Created `documentation/API_CONTRACT_V1.md` and updated `API_CONTRACT_DRAFT.md`.

---

## 3. Database Queries & Performance Design

- Synchronous FastAPI route handlers (`def`) matched with synchronous SQLAlchemy `Session` (`psycopg` v3) so FastAPI runs DB calls in its threadpool without blocking the async event loop.
- Single-query joins (`Hospital` + `FacilityLocation`, `MedicalService` + `DiagnosticPrice`, `DiagnosticPrice` + `MedicalService`) eliminate N+1 queries.
- Batched `IN (...)` lookup for `DoctorHospitalAffiliation` in `list_professionals`.
- Single `UNION ALL` query across all 9 child tables in `sources_service.py` calculates per-source and per-table record counts in one database round-trip.
- SQL-level `WHERE`, `ORDER BY`, `LIMIT`, and `OFFSET` pagination; never loads full tables into Python memory.
- Rate/price sorting uses `.nullslast()` so `NULL` values sort predictably at the end.

---

## 4–6. Schemas, Filters & Pagination Behavior

- `page` defaults to `1` (`ge=1`), `page_size` defaults to `20` (`ge=1, le=100`).
- `total_items` and `total_pages` are computed dynamically via `SELECT COUNT(*)`.
- Empty search results return `items: []`, `total_items: 0`, `total_pages: 0`, `has_next: false`, `has_prev: false`.
- Explicit `Literal[...]` allowlists constrain `sort_by` and `sort_order` (returning `422 VALIDATION_ERROR` on invalid fields).
- Specialty filtering (`specialty_code`) uses padded pipe token matching (`'|' || current_specialities || '|' ILIKE '%|CODE|%'`) so `S1` does not falsely match `S16`.

---

## 7–8. Source Provenance, NULL & Zero-Value Handling

- Every list response includes `meta.source_ids` derived from returned records; every detail endpoint embeds `SourceSummary` (`original_url: null` preserved).
- **Facilities:** `address`, `locality`, `pin_code`, `latitude`, `longitude` return `null` with `has_coordinates: false`; `accreditations: []` (`accreditations_available: false`); `linked_professionals: []` (`affiliations_available: false`).
- **Professionals:** `hospital_affiliations: []`, `affiliations_available: false`, and explicit `meta.notice` explaining no verified hospital affiliation data exists.
- **Diagnostics:** `DIAG_0042` (`VITAMIN D`) preserves `price: null`, `is_price_missing: true`, `price_status: "not_listed"`, and `price_scope: "Reference Standard Rate — Not hospital-specific"`.
- **Procedures:** Deleted/cross-referenced rows (`28` items, e.g., `CGHS_0384`) are excluded unless `include_deleted=true`; both `non_nabh_rate` and `nabh_rate` remain `null`; duplicate procedure names across different sections (`Serum Iron`: `CGHS_1457` & `CGHS_1515`) are preserved; every item carries `tariff_scope: "CGHS Bhopal Reference Rate — Not hospital-specific"`.
- **Medicines:** Zero-MRP items (`353` items, e.g., `drug_code=701`) preserve `mrp: 0.0`, `is_zero_mrp: true`, `mrp_status: "not_published_zero_mrp"`, and `mrp_notice: "MRP not published in source; does not mean the medicine is free."`.

---

## 9. API Security Measures

- Parameterized SQLAlchemy expressions throughout (`escape_like` escapes `%`, `_`, `\` in `ILIKE` queries).
- Read-only `GET` endpoints only; no mutation endpoints exposed.
- Phase 2 RLS and revoked `PUBLIC`/`anon`/`authenticated` grants remain intact on Supabase; frontend accesses data solely through FastAPI.
- Sanitized `SQLAlchemyError` (`503 DATABASE_UNAVAILABLE`) and `500 INTERNAL_SERVER_ERROR` handlers never expose SQL queries, hostnames, or database credentials.

---

## 10–12. Automated Tests, Live Supabase Verification & Performance

### Pytest (`backend/.venv/Scripts/python.exe -m pytest -v`)
- **Result:** **`35 passed, 1 warning in 4.99s`**
  - `tests/test_api_v1.py`: `8` passed (all Phase 4 routers, filters, pagination bounds, NULLs, zero-MRP, deleted procedures, facets, sources, metadata, 400/404/422 envelopes).
  - `tests/test_health.py` (`10` passed), `tests/test_database.py` (`6` passed), `tests/test_models.py` (`5` passed), `tests/test_ingestion.py` (`6` passed) — full Phase 1–3 regression pass.

### Live Supabase Read-Only Endpoint Probe
Verified live against Supabase PostgreSQL (`5,254` rows) via `TestClient(app)`:
- `GET /health` -> `200` (`{"status": "ok", "database": "connected"}`)
- `GET /api/v1/meta/summary` -> `200` (`233` hospitals, `156` professionals, `159` services, `159` diagnostic prices, `1,856` procedures / `1,828` active, `2,453` medicines / `2,100` priced / `353` zero-MRP, `0` affiliations, `0` accreditations, `5` sources, `22` districts, `0` facilities with coordinates)
- `GET /api/v1/sources` -> `200` (`SRC_CGHS_BPL`: `1,856`, `SRC_DIAG_LIST`: `318`, `SRC_DOC_ABDM`: `156`, `SRC_HOSP_MP`: `466`, `SRC_PMBI_MRP`: `2,453`)
- `GET /api/v1/facilities?district=Bhopal&page_size=5` -> `200` (`total_items: 14`, first: `AIIMS Bhopal`) — `777.5 ms`
- `GET /api/v1/facilities/facets` -> `200` (`22` districts, `53` specialty codes)
- `GET /api/v1/diagnostic-prices/DIAG_0042` -> `200` (`price: null`, `is_price_missing: true`) — `613.5 ms`
- `GET /api/v1/procedure-prices?q=Serum+Iron` -> `200` (`total_items: 2`: `CGHS_1457`, `CGHS_1515`) — `782.7 ms`
- `GET /api/v1/procedure-prices/CGHS_0384` -> `200` (`is_deleted_or_cross_ref: true`, rates `null`) — `605.3 ms`
- `GET /api/v1/medicines/701` -> `200` (`mrp: 0.0`, `is_zero_mrp: true`, non-free notice) — `625.2 ms`
- `GET /api/v1/facilities/NON_EXISTENT_ID` -> `404` (`RESOURCE_NOT_FOUND`) — `608.4 ms`

*(Latency note: ~`600–980 ms` per query reflects cross-region network RTT from local Windows dev to Supabase `ap-northeast-1` Tokyo pooler; warm Render co-located queries will be significantly faster.)*

---

## 13. Known Limitations

1. Empty `doctor_hospital_affiliations` (`0` rows) and `accreditations` (`0` rows) prevent doctor-hospital linking and NABH badge filtering.
2. `facility_locations` lacks street addresses, PIN codes, and coordinates (`0/233`), limiting location discovery to `district` and `state`.
3. Substring `ILIKE '%...%'` queries currently perform case-insensitive scans rather than `pg_trgm` GIN trigram index lookups (planned for Phase 5).

---

## 14. Exact Requirements for Phase 5 (Search & Query Optimization)

1. User approval of Phase 4 report to begin Phase 5.
2. Create Alembic migration adding `pg_trgm` GIN indexes (`extensions.gin_trgm_ops`) on `hospitals.hospital_name`, `doctors.doctor_name`, `medical_services.service_name`, `procedure_prices.procedure_name`, and `medicine_prices.generic_name`.
3. Enhance search ranking (`similarity()` / relevance ordering when `q` is provided) and add section/category facet helper endpoints if needed while preserving Phase 4 response contracts.
