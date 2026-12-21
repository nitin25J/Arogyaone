# AROGYAONE — PHASE 9A: READ-ONLY BACKEND INTEGRATION AUDIT

**Project Root:** `D:\PROGRAMING FILE\Arogyaone`  
**Backend Path:** `D:\PROGRAMING FILE\Arogyaone\backend`  
**Audit Date:** 2026-12-21  
**Audit Mode:** Strictly Read-Only (zero source files modified, zero DB writes, zero Git changes, zero mocks used for live probes)  
**Runtime:** Python `3.13.15` | FastAPI `0.168.3` | SQLAlchemy `2.1.10` | Pydantic `2.14.4` | `google-genai` `3.12.0` | PostgreSQL `17.12` (Supabase Session Pooler)

---

## 1. Executive Summary

A complete read-only integration audit was executed across the Arogyaone backend (Phases 1–8), inspecting actual source files, configuration, Alembic migrations, OpenAPI schema, live Supabase PostgreSQL database state, and live FastAPI endpoint responses.

**Overall Backend Handoff Verdict: `READY WITH PRODUCTION HARDENING NOTES (CONDITIONAL GO)`**

- **VERIFIED:** Core FastAPI initialization, all `23` registered OpenAPI routes, Supabase PostgreSQL `17.12` connectivity and schema (`ce1c86df94c5`, `5,254` dataset rows, `8` GIN `pg_trgm` indexes, `17` RLS-enabled domain tables), hospital/professional/service/pricing/comparison/cost-estimation/search-suggestion APIs, Phase 7 fail-closed clinical navigation (`503`), assistant clinical boundary refusal (`200`), live `gemini-helium` -> `gemini-3.5-flash-lite` automatic fallback, `X-Request-ID` propagation, sanitized error handling (`400`/`404`/`422`/`503`), secret redaction, and the `67`-test Phase 1–8 regression suite (`67 passed in 8.41s`).
- **FAILED:** **None** (`0` failing endpoints, `0` failing tests, `0` schema mismatches, `0` fabricated records, `0` secret leaks).
- **NOT VERIFIED:** Post-remediation live `gemini-helium` execution with `thinking_level="MINIMAL"` and live `gemini-helium` `response_schema` structured JSON output (Free Tier `20` RPD limit exhausted), live primary-model LLM synthesis for 5 remaining prompt categories, concurrency/load behavior, deployed Render runtime, and live browser frontend integration.

**Issue Counts:** `0` Critical | `1` High | `4` Medium | `5` Low.

---

## 2. Complete Endpoint Inventory (`23` Routes / `23` Paths)

Inspected directly from `app.openapi()` (`OpenAPI 3.1.0`):

| # | Method | Path | Tag | Live Probe Status | Latency (ms) | Verification |
|---|---|---|---|---|---|---|
| 1 | `GET` | `/health/live` | Health | `200 OK` | `33.2` | `VERIFIED` |
| 2 | `GET` | `/health` | Health | `200 OK` (`database: "connected"`) | `784.6` | `VERIFIED` |
| 3 | `GET` | `/api/v1/meta/summary` | Metadata | `200 OK` | `3571.4` | `VERIFIED` |
| 4 | `GET` | `/api/v1/sources` | Sources | `200 OK` (`5` sources) | `1073.6` | `VERIFIED` |
| 5 | `GET` | `/api/v1/sources/{source_id}` | Sources | `200 OK` (`SRC_CGHS_BPL`) | `1026.3` | `VERIFIED` |
| 6 | `GET` | `/api/v1/facilities` | Facilities | `200 OK` (Bhopal: `14`; fuzzy `AIMS Bhopal`: `8`) | `1026.7–1322.0` | `VERIFIED` |
| 7 | `GET` | `/api/v1/facilities/facets` | Facilities | `200 OK` (`22` districts, `53` specialty codes) | `1641.0` | `VERIFIED` |
| 8 | `GET` | `/api/v1/facilities/{hospital_id}` | Facilities | `200 OK` (`HOSP23G100126`) | `1125.7` | `VERIFIED` |
| 9 | `GET` | `/api/v1/professionals` | Professionals | `200 OK` (`156` total; `q=Sharma`: `3`) | `1230.6–1636.2` | `VERIFIED` |
| 10 | `GET` | `/api/v1/professionals/{doctor_id}` | Professionals | `200 OK` (`71-5603-1670-8145`) / `404` | `819.5–1028.2` | `VERIFIED` |
| 11 | `GET` | `/api/v1/services` | Medical Services | `200 OK` (`159` total) | `1024.1` | `VERIFIED` |
| 12 | `GET` | `/api/v1/services/{service_id}` | Medical Services | `200 OK` (`SVC_DIAG_0001`) / `404` | `820.8–821.6` | `VERIFIED` |
| 13 | `GET` | `/api/v1/diagnostic-prices` | Diagnostic Prices | `200 OK` (`159` total) | `1021.1` | `VERIFIED` |
| 14 | `GET` | `/api/v1/diagnostic-prices/{diagnostic_id}` | Diagnostic Prices | `200 OK` (`DIAG_0042` missing price preserved) | `818.1` | `VERIFIED` |
| 15 | `GET` | `/api/v1/procedure-prices` | Procedure Prices | `200 OK` (active: `1828`; incl_deleted: `1856`) | `1025.6–1123.8` | `VERIFIED` |
| 16 | `GET` | `/api/v1/procedure-prices/{procedure_id}` | Procedure Prices | `200 OK` (`CGHS_0001`) | `819.8` | `VERIFIED` |
| 17 | `GET` | `/api/v1/medicines` | Medicines | `200 OK` (`2453` total; fuzzy `Paracetmol`: `43`) | `1022.4–1577.5` | `VERIFIED` |
| 18 | `GET` | `/api/v1/medicines/{drug_code}` | Medicines | `200 OK` (`701` zero-MRP preserved) | `674.9` | `VERIFIED` |
| 19 | `GET` | `/api/v1/search/suggestions` | Search | `200 OK` (`q=Bhopal`: `5`; `q=a`: `0`) | `15.4–3583.7` | `VERIFIED` |
| 20 | `POST` | `/api/v1/cost-estimates` | Cost Estimation | `200 OK` (mixed 4-item payload) | `1319.0` | `VERIFIED` |
| 21 | `POST` | `/api/v1/comparisons/facilities` | Comparisons | `200 OK` (`ranking_applied: false`) / `400` dup | `10.5–1230.2` | `VERIFIED` |
| 22 | `POST` | `/api/v1/navigation/specialty-recommendations` | Clinical Navigation | `503 CLINICAL_ROUTING_NOT_CONFIGURED` | `818.8` | `VERIFIED` |
| 23 | `POST` | `/api/v1/assistant/chat` | AI Assistant | `200` refusal (`241.1 ms`) & live fallback (`7657.99 ms`) | `241.1–7657.99` | `VERIFIED` (partial primary quota-blocked) |

Also verified live: `GET /docs` (`200 OK`, `5.2 ms`), `GET /openapi.json` (`200 OK`, `4.6 ms`), `OPTIONS /api/v1/facilities` allowed origin `http://localhost:3000` (`200`, `ACAO` echoed), disallowed origin `https://evil.example.com` (`400`, no `ACAO`), `GET /api/v1/auth/me` (`404`, confirming no backend auth endpoints exist).

---

## 3. Integration Dependency Map

```mermaid
flowchart LR
    FE["Frontend Client (External Auth)"] -->|"HTTPS JSON / CORS / X-Request-ID"| MW["RequestContextMiddleware & CORSMiddleware (main.py)"]
    MW --> API["FastAPI v1 Routers (router.py)"]
    API --> SVC["Domain Services (18 modules)"]
    API --> AI["Assistant Orchestrator (assistant_service.py)"]
    AI -->|"9 allow-listed read tools + cache"| SVC
    AI -->|"Primary / Single-hop Fallback"| PROV["GeminiProviderAdapter (ai_provider.py)"]
    PROV -->|"Shared AI_API_KEY"| G1["Google Gemini Helium"]
    PROV -.->|"Model-specific 429 only"| G2["Google Gemini 3.5 Flash-Lite"]
    SVC -->|"SQLAlchemy 2.1 + psycopg v3 (SSL)"| DB["Supabase PostgreSQL 17.12 (ap-northeast-1)"]
    NAV["navigation_service.py"] -->|"Fail-closed 503 check"| DB
    GOV["clinical_governance_service.py (Isolated; no public route)"] -.-> DB
```

---

## 4. Database Verification Evidence (Live Read-Only Inspection)

Inspected directly against Supabase PostgreSQL via `get_engine()` ([session.py](file:///D:/PROGRAMING%20FILE/Arogyaone/backend/app/db/session.py)):

- **Engine Version:** `PostgreSQL 17.12 on x86_64-pc-linux-gnu`
- **Alembic Revision:** `['ce1c86df94c5']` (matches single head migration chain: `997ac06909fa` -> `1160783d8305` -> `abe17b40e99d` -> `ce1c86df94c5`)
- **Extension:** `pg_trgm` version `1.6` installed in schema `extensions`
- **GIN Trigram Indexes Verified (`8`):**
  - `doctors.ix_doctors_doctor_name_trgm`, `doctors.ix_doctors_registering_council_trgm`
  - `hospitals.ix_hospitals_hospital_name_trgm`
  - `medical_services.ix_medical_services_service_name_trgm`
  - `medicine_prices.ix_medicine_prices_generic_name_trgm`, `medicine_prices.ix_medicine_prices_unit_size_trgm`
  - `procedure_prices.ix_procedure_prices_procedure_name_trgm`, `procedure_prices.ix_procedure_prices_section_trgm`
- **Row-Level Security (RLS):** Enabled on all **`17`** domain/clinical tables in `public`; disabled only on `alembic_version`.
- **Exact Live Table Counts (`5,254` dataset rows + `7` empty Phase 7 tables):**

| Table | Rows | Data Integrity Flag Verified |
|---|---|---|
| `sources` | `5` | Database-driven `pricing_scope` present |
| `hospitals` | `233` | `14` in Bhopal; `22` districts; `1` state (`MADHYA PRADESH`) |
| `facility_locations` | `233` | `0` rows with lat/lng coordinates (`NULL` preserved) |
| `doctors` | `156` | Unlinked to hospitals; distinct categories preserved |
| `doctor_hospital_affiliations` | `0` | Empty (no fabricated links) |
| `accreditations` | `0` | Empty (no inferred NABH/NABL claims) |
| `medical_services` | `159` | Diagnostic catalog only; not hospital-linked |
| `diagnostic_prices` | `159` | `1` missing price (`is_price_missing = true`, `DIAG_0042`) |
| `procedure_prices` | `1,856` | `1,828` active + `28` deleted/cross-ref (`is_deleted_or_cross_ref = true`) |
| `medicine_prices` | `2,453` | `353` zero-MRP (`is_zero_mrp = true`, never marked free) |
| Phase 7 clinical tables (7 tables) | `0` each | Empty; routing fails closed with `503` |

---

## 5. Configuration, API Contract & Frontend Compatibility

- **`.env` vs Settings Parity:** `backend/.env` defines keys `['APP_NAME', 'APP_VERSION', 'ENVIRONMENT', 'DEBUG', 'API_V1_PREFIX', 'CORS_ORIGINS', 'LOG_LEVEL', 'DATABASE_URL', 'AI_API_KEY']` (values never read/exposed). All AI tuning settings (`ai_model="gemini-helium"`, `ai_fallback_enabled=True`, `ai_fallback_model="gemini-3.5-flash-lite"`, `ai_thinking_level="MINIMAL"`, `ai_timeout_seconds=60.0`, `ai_max_input_chars=1000`, `ai_max_output_tokens=2048`, `ai_max_tool_rounds=4`) resolve cleanly from centralized defaults in [config.py](file:///D:/PROGRAMING%20FILE/Arogyaone/backend/app/core/config.py).
- **`.gitignore` Hygiene:** `backend/.gitignore` explicitly excludes `.env` and `.env.*` while allowing `.env.example`.
- **Standardized Envelope & Headers:** All error responses conform to `ErrorResponse` (`error.code`, `error.message`, `error.details`, `error.request_id`) with matching `X-Request-ID` header (also exposed via CORS `expose_headers=["X-Request-ID"]`).
- **Stateless No-Auth Boundary:** Zero JWT/login middleware; frontend handles auth independently. `POST /api/v1/assistant/chat` rejects `conversation_id` (`422 extra_forbidden`).
- **Observed Schema Difference (Intentional Guardrail):** `POST /api/v1/cost-estimates` accepts up to `50` items (`CostEstimateRequest`), whereas assistant tool `estimate_reference_cost` caps LLM-triggered requests at `25` items (`EstimateReferenceCostArgs`).
- **Database Outage Behavior (Verified Live in Sandbox):** When PostgreSQL is unreachable, `/health` returns `503 {"status": "degraded", "database": "disconnected"}` and domain routes return sanitized `503 DATABASE_UNAVAILABLE` with zero credentials or stack traces leaked.

---

## 6. Verification Status by Audit Scope

| # | Audit Scope Area | Status | Evidence Summary |
|---|---|---|---|
| 1 | FastAPI startup & configuration | `VERIFIED` | Starts cleanly, `23` routes registered, `.env` keys resolved safely |
| 2 | Supabase PostgreSQL & schema | `VERIFIED` | PG `17.12`, head `ce1c86df94c5`, `5,254` rows, `8` GIN indexes, `17` RLS tables |
| 3 | All registered endpoints & contracts | `VERIFIED` | All `23` routes probed live against Supabase + OpenAPI `3.1.0` |
| 4 | Hospital & facility search | `VERIFIED` | List, Bhopal (`14`), fuzzy (`8`), facets (`22`/`53`), detail (`HOSP23G100126`) |
| 5 | Doctors & medical services | `VERIFIED` | Professionals (`156`, search `Sharma`: `3`, unlinked notice), Services (`159`) |
| 6 | Diagnostic, procedure & medicine pricing | `VERIFIED` | `DIAG_0042` null preserved, `1828`/`1856` procs, `701` zero-MRP warning preserved |
| 7 | Cost estimation & facility comparison | `VERIFIED` | Mixed estimate `200` (`patient_payable_total: null`), comparison `ranking_applied: false` |
| 8 | Gemini Helium -> Flash-Lite fallback | `VERIFIED` (live fallback) / `NOT VERIFIED` (post-fix primary) | Live `429` -> `gemini-3.5-flash-lite` `200 OK` (`req_deda1024b33b`, `fallback_used: true`, `provider_attempts: 3`); post-remediation live `gemini-helium` `thinking_level="MINIMAL"` awaits quota reset |
| 9 | Tool calling & DB retrieval | `VERIFIED` | All 9 tools verified live against Supabase + allow-list blocks SQL/writes |
| 10 | Clinical safety, fail-closed & secret redaction | `VERIFIED` | Nav `503`, assistant refusal `200` (`0` LLM calls), `clinical_governance_service.py` unexposed, secrets redacted |
| 11 | Error handling, logging, timeouts & retries | `VERIFIED` | `400`/`404`/`422`/`503` standardized JSON, `X-Request-ID`, single-hop retry limit |
| 12 | Frontend-facing API compatibility | `VERIFIED` (contract/CORS) / `NOT VERIFIED` (live browser) | CORS preflight `200`/`400`, stateless no-auth contract; no live browser test run yet |

---

## 7. Failed or Unverified Functionality

- **Failed:** None (`0`).
- **Not Verified (Explicitly Deferred / Quota-Blocked):**
  1. Post-remediation live `gemini-helium` `generateContent` using `thinking_level="MINIMAL"` and live `gemini-helium` `response_schema` JSON output (Free Tier `20` RPD exhausted).
  2. Live primary-model (`gemini-helium`) LLM-synthesized responses for 5 prompt categories: professional search, zero-MRP medicine, cost estimation, facility comparison, source provenance (underlying DB tools verified live; orchestration verified via mocked tests).
  3. Production hosting runtime (no Render manifest/container or deployed URL present).
  4. Load/concurrency testing against `pool_size=3`, `max_overflow=2`.
  5. Live browser UI integration against a deployed frontend origin.

---

## 8. Severity-Wise Issue Inventory & Recommended Fixes (Not Implemented)

| ID | Severity | File Path & Reference | Actual Finding | Recommended Fix (Phase 9B) |
|---|---|---|---|---|
| `HIGH-01` | **HIGH** | [config.py](file:///D:/PROGRAMING%20FILE/Arogyaone/backend/app/core/config.py#L103-L120) / Google AI Studio Tier | Primary `gemini-helium` runs on Google AI Studio Free Tier (`20` RPD), exhausted after ~10 tool-assisted turns/day. Runtime fallback mitigates availability, not production capacity. | Upgrade Google AI Studio billing tier or set quota alerts/budget caps prior to public launch. |
| `MED-01` | **MEDIUM** | Project root / [main.py](file:///D:/PROGRAMING%20FILE/Arogyaone/backend/app/main.py#L102-L104) | No deployment manifest (`render.yaml`, `Dockerfile`, or `Procfile`) exists; `/docs`, `/redoc`, and `/openapi.json` remain unconditionally enabled even if `ENVIRONMENT=production`. | Add `render.yaml`/start command for Phase 9B and optionally gate interactive docs behind environment configuration if desired. |
| `MED-02` | **MEDIUM** | [metadata_service.py](file:///D:/PROGRAMING%20FILE/Arogyaone/backend/app/services/metadata_service.py#L22-L70) & [suggestions_service.py](file:///D:/PROGRAMING%20FILE/Arogyaone/backend/app/services/suggestions_service.py#L30-L120) | Live remote pooler latency hit `3571.4 ms` on `/api/v1/meta/summary` (`12` sequential SQL queries) and `3583.7 ms` on `/api/v1/search/suggestions` (`5` sequential per-entity queries). | Combine counts into a single SQL CTE/scalar subquery and add a short TTL cache for static catalog counts/facets; optionally co-locate Render region near Supabase `ap-northeast-1`. |
| `MED-03` | **MEDIUM** | [main.py](file:///D:/PROGRAMING%20FILE/Arogyaone/backend/app/main.py) / [assistant.py](file:///D:/PROGRAMING%20FILE/Arogyaone/backend/app/api/v1/endpoints/assistant.py) | No per-IP or global rate limiting middleware protects public endpoints — especially `POST /api/v1/assistant/chat` (quota/cost-bearing). | Add lightweight rate limiting (e.g. SlowAPI or reverse-proxy rules on Render/Cloudflare) before exposing publicly. |
| `MED-04` | **MEDIUM** | Dataset / Supabase tables | Source data lacks hospital addresses/coordinates (`0/233`), doctor affiliations (`0`), accreditations (`0`), specialty code definitions (`53` opaque codes), `DIAG_0042` price, `353` PMBI MRPs, and clinical mappings (`0`). | Retain honest `NULL`/unavailable flags in UI; do not fabricate missing records. |
| `LOW-01` | **LOW** | Supabase `public.alembic_version` | `public.alembic_version` has `rls_enabled: false` (all `17` data tables have RLS enabled). Contains only revision string `ce1c86df94c5`. | Enable RLS on `alembic_version` (no public policies) to clear Supabase Security Advisor warnings. |
| `LOW-02` | **LOW** | [main.py](file:///D:/PROGRAMING%20FILE/Arogyaone/backend/app/main.py#L118-L119) | `CORSMiddleware` allows `PUT`, `PATCH`, `DELETE` and `allow_headers=["*"]`, though API routes use only `GET` and `POST`. | Restrict `allow_methods` to `["GET", "POST", "OPTIONS"]` and explicit headers in Phase 9B. |
| `LOW-03` | **LOW** | [logging.py](file:///D:/PROGRAMING%20FILE/Arogyaone/backend/app/core/logging.py#L70) | Configures `httpx`/`httpcore` explicitly but omits `httpx2` (used by `google-genai` `3.12.0`); currently still propagates to root JSON handler with redaction. | Add `"httpx2"` to the logger list for explicit consistency. |
| `LOW-04` | **LOW** | [search_engine.py](file:///D:/PROGRAMING%20FILE/Arogyaone/backend/app/services/search_engine.py#L48-L49), detail services | Uses f-string `SET LOCAL` on Pydantic-validated floats (not user-injectable); detail services use inner `.join(Source)` vs list `.outerjoin(Source)`. | Switch to parameterized `SELECT set_config(..., :val, true)` and align docstring/joins. |
| `LOW-05` | **LOW** | [env.py](file:///D:/PROGRAMING%20FILE/Arogyaone/backend/alembic/env.py#L10), [cost_estimate.py](file:///D:/PROGRAMING%20FILE/Arogyaone/backend/app/schemas/cost_estimate.py), [assistant_retrieval.py](file:///D:/PROGRAMING%20FILE/Arogyaone/backend/app/services/assistant_retrieval.py) | Minor doc drift (`env.py` says `10 ORM models` instead of `17`), API cost-estimate cap (`50`) vs tool cap (`25`), and rounded `Decimal` serialized as JSON `float`; no root `.gitignore` observed (only `backend/.gitignore`). | Update docstring, document cap difference for frontend, add root `.gitignore` before publishing. |

---

## 9. Final Backend Handoff Readiness Assessment

- **Frontend Integration Readiness:** **GO** — All 23 endpoints are live-verified, contract-stable, CORS-aware, stateless (no JWT required), and honestly expose missing data and provenance.
- **Production Public Traffic Readiness:** **CONDITIONAL GO (Complete Phase 9B First)** — Before opening to live public traffic, address `HIGH-01` (Gemini billing/quota tier), `MED-01` (Render deployment manifest & env setup), `MED-02` (region co-location / query batching for `meta/summary` and `search/suggestions`), and `MED-03` (rate limiting on `/api/v1/assistant/chat`).

*Audit completed strictly read-only. Phase 9B has not been started.*
