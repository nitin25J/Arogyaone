# AROGYAONE — PHASE 8: GROUNDED AI ASSISTANT IMPLEMENTATION REPORT (NO BACKEND AUTH)

**Date:** 2026-12-21  
**Project Root:** `D:\PROGRAMING FILE\Arogyaone`  
**Baseline:** Phases 0–7B complete (`ce1c86df94c5`)  
**Status:** **COMPLETE (Stateless, Database-Grounded AI Assistant Implemented Without Backend Authentication; Fail-Closed `503 AI_PROVIDER_NOT_CONFIGURED` Pending API Key)**

---

## 1. Pre-Implementation Audit & Corrected Scope

Per [PHASE_8_PRE_IMPLEMENTATION_AUDIT.md](file:///D:/PROGRAMING%20FILE/Arogyaone/reports/phase_8/PHASE_8_PRE_IMPLEMENTATION_AUDIT.md) and the Phase 8 scope directive:
- Backend authentication, JWT verification, Supabase Auth integration, login/signup endpoints, user sessions, and password management are **strictly excluded** (handled independently by the frontend).
- Existing `backend/.env` keys (`APP_NAME`, `APP_VERSION`, `ENVIRONMENT`, `DEBUG`, `API_V1_PREFIX`, `CORS_ORIGINS`, `LOG_LEVEL`, `DATABASE_URL`) contain **no** AI provider credentials.
- No frontend application files exist yet; full endpoint URLs, schemas, real database examples, CORS setup, and frontend environment variable instructions are documented in [API_CONTRACT_V1.md](file:///D:/PROGRAMING%20FILE/Arogyaone/documentation/API_CONTRACT_V1.md).

---

## 2. AI Provider Selection & Rationale

- **Selected Provider:** Official **Google Gemini API via `google-genai==3.12.0`** (`AIProviderAdapter` / `GeminiProviderAdapter` in `backend/app/services/ai_provider.py`).
- **Rationale:** Direct lightweight SDK supporting structured JSON function calling (`FunctionDeclaration`), bounded HTTP request timeouts, output token caps, and clean compatibility with Python `3.13.15` — avoiding LangChain or LangGraph overhead.

---

## 3. Provider Configuration Status

- Centralized in `Settings` (`backend/app/core/config.py`) and documented in `backend/.env.example`:
  - `ASSISTANT_ENABLED=true`
  - `AI_PROVIDER="gemini"`
  - `AI_MODEL="gemini-2.5-flash"`
  - `AI_API_KEY` (`SecretStr | None`, **currently unset**)
  - `AI_TIMEOUT_SECONDS=15.0`
  - `AI_MAX_INPUT_CHARS=1000`
  - `AI_MAX_OUTPUT_TOKENS=1024`
  - `AI_MAX_TOOL_ROUNDS=4`
- **Current Live Status:** **NOT CONFIGURED (`AI_API_KEY` unset).** `build_ai_provider()` raises HTTP `503 AI_PROVIDER_NOT_CONFIGURED` with zero simulated AI responses.

---

## 4. Grounded Retrieval Architecture

Implemented in `backend/app/services/assistant_retrieval.py` and `backend/app/services/assistant_service.py`:
1. The model never executes arbitrary SQL, never writes to PostgreSQL, and never computes independent pricing or facility rankings.
2. Tool names and JSON arguments are validated server-side against strict Pydantic v2 models (`ConfigDict(extra="forbid")`).
3. Every tool delegates to Arogyaone's existing Phase 4–6 service-layer functions.
4. `RetrievalAccumulator` deterministically captures `referenced_records`, `sources` (fetched from `sources` in PostgreSQL), `pricing_scopes` (`sources.pricing_scope`), and `unavailable_data_notices` (`missing_price`, `is_zero_mrp`, `patient_payable_total: null`, missing coordinates/affiliations, `ranking_applied: false`) directly from service results.

---

## 5. Database Tools & Allow-List

`ALLOWED_TOOLS` permits strictly **9 read-only operations**:
1. `search_facilities` -> `facilities_service.list_facilities` (`limit <= 10`)
2. `search_professionals` -> `professionals_service.list_professionals` (`limit <= 10`)
3. `search_services` -> `services_service.list_services` (`limit <= 10`)
4. `search_diagnostic_prices` -> `diagnostic_prices_service.list_diagnostic_prices` (`limit <= 10`)
5. `search_procedure_prices` -> `procedure_prices_service.list_procedure_prices` (`limit <= 10`)
6. `search_medicines` -> `medicines_service.list_medicines` (`limit <= 10`)
7. `estimate_reference_cost` -> `cost_estimation_service.calculate_cost_estimate` (`1..25` items)
8. `compare_facilities` -> `comparison_service.compare_facilities` (`2..5` `hospital_id` values)
9. `get_source_information` -> `sources_service.list_sources` / `get_source_detail`

Any disallowed tool call (`execute_sql`, `drop_table`, `approve_clinical_mapping`, etc.) is rejected with `status="validation_error"`.

---

## 6. Access Policy & Frontend Integration (No Backend Auth)

- **Zero Backend Auth:** Removed `security.py`, `auth.py` schema/endpoint, `test_auth.py`, `pyjwt`, and all JWT settings/dependencies. `GET /api/v1/auth/me` is not present (`404 NOT_FOUND`).
- **Stateless APIs & CORS:** All `/api/v1/*` healthcare endpoints and `POST /api/v1/assistant/chat` are stateless and require no JWT flow. CORS uses environment-driven `CORS_ORIGINS` (`http://localhost:3000`, `http://127.0.0.1:3000`, `http://localhost:5173`, `http://127.0.0.1:5173` defaults for local frontend development) with `allow_credentials=False`.
- **Frontend Integration Contract:** [API_CONTRACT_V1.md](file:///D:/PROGRAMING%20FILE/Arogyaone/documentation/API_CONTRACT_V1.md) documents exact URLs, HTTP methods, schemas, live DB examples, pagination/filtering, CORS setup, and frontend env vars (`VITE_API_BASE_URL` / `NEXT_PUBLIC_API_BASE_URL`).

---

## 7. Assistant API Contract

- **Endpoint:** `POST /api/v1/assistant/chat` (`backend/app/api/v1/endpoints/assistant.py`)
- **Request (`AssistantChatRequest`, `extra="forbid"`):** `message` (`2..AI_MAX_INPUT_CHARS` chars) and optional `language` (no `conversation_id` persistence).
- **Response (`AssistantChatResponse`):** `request_status` (`answered` | `insufficient_evidence` | `clinical_boundary_refusal`), `assistant_message`, `referenced_records`, `sources`, `pricing_scopes`, `unavailable_data_notices`, `tool_operations`, and `disclaimer`.
- **Error Responses:** `422 VALIDATION_ERROR`, `429 AI_PROVIDER_RATE_LIMITED`, `502 AI_PROVIDER_ERROR` / `AI_PROVIDER_INVALID_RESPONSE`, `503 AI_PROVIDER_NOT_CONFIGURED`, `504 AI_PROVIDER_TIMEOUT`.

---

## 8. Clinical Safety, Privacy & Security

- `_detect_prohibited_clinical_intent()` + `SYSTEM_INSTRUCTION` block diagnosis, differential diagnosis, medication prescribing/dosage/duration recommendations, emergency triage/severity scoring, and unverified symptom-to-specialty routing (`request_status="clinical_boundary_refusal"`), without making paid model calls or inventing emergency numbers.
- Phase 7B `POST /api/v1/navigation/specialty-recommendations` remains fail-closed (`503 CLINICAL_ROUTING_NOT_CONFIGURED`).
- `redact_sensitive_text()` in `backend/app/core/logging.py` redacts database passwords, bearer tokens, query-string credentials, and Google API keys (`AIza...`). Raw user chat messages and symptom queries are never persisted or written to structured logs.

---

## 9. Automated Test Results

Executed `pytest -v` in `backend/` across Phases 1–8 using mocked provider responses and isolated SQLite fixtures (zero paid LLM calls):
- `tests/test_api_v1.py`: 9 passed
- `tests/test_assistant.py`: 4 passed *(confirms `404` on `/api/v1/auth/me`, `503 AI_PROVIDER_NOT_CONFIGURED` when key unset/disabled without JWT, all 9 allow-listed retrieval tools + SQL/write rejection, end-to-end grounded flow + clinical boundary refusals + zero PHI logging + stateless rejection of `conversation_id` + secret redaction, and `504`/`429`/`502` provider error handling)*
- `tests/test_clinical_navigation.py`: 6 passed
- `tests/test_comparisons.py`: 3 passed
- `tests/test_cost_estimation.py`: 7 passed
- `tests/test_database.py`: 7 passed
- `tests/test_health.py`: 10 passed
- `tests/test_ingestion.py`: 7 passed
- `tests/test_models.py`: 5 passed
- `tests/test_search.py`: 5 passed
- **Total:** **`63 passed` in `11.47s`** (zero failures, zero skipped tests, zero warnings).

---

## 10. Live Verification

Executed read-only against active `.env` and live Supabase PostgreSQL:
- `GET /api/v1/auth/me` -> HTTP `404` `NOT_FOUND` (confirms no backend auth exists)
- `POST /api/v1/assistant/chat` -> HTTP `503` `AI_PROVIDER_NOT_CONFIGURED` (confirms direct fail-closed state without requiring JWT)
- `POST /api/v1/navigation/specialty-recommendations` -> HTTP `503` `CLINICAL_ROUTING_NOT_CONFIGURED`
- `GET /api/v1/facilities?district=Bhopal&page_size=1` -> HTTP `200 OK` (`AIIMS Bhopal`, `total_items: 14`, `has_coordinates: false`)
- `POST /api/v1/cost-estimates` (real IDs `DIAG_0001`, `CGHS_0001`, `701`) -> HTTP `200 OK` (`currency: "INR"`, `currency_status: "single_currency"`, `patient_payable_total: null`, `pricing_scope_status: "verified"`)
- `/openapi.json` -> HTTP `200 OK` (includes `/api/v1/assistant/chat`; excludes `/api/v1/auth/me`)

---

## 11. Missing Prerequisites & Known Limitations

- **AI Provider Credential (`AI_API_KEY`):** Currently unset in `backend/.env`; live Gemini inference remains fail-closed (`503 AI_PROVIDER_NOT_CONFIGURED`) until a valid key is configured server-side.
- **Stateless Chat:** Multi-turn conversation persistence is intentionally omitted for privacy minimization.
- **Dataset & Clinical Scope:** Hospital addresses/coordinates (`0/233`), doctor affiliations (`0`), accreditations (`0`), hospital-specific prices, and clinical symptom routing remain unavailable and are surfaced honestly.
