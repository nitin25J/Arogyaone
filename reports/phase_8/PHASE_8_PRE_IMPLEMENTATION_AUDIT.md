# AROGYAONE — PHASE 8 PRE-IMPLEMENTATION AUDIT (REVISED SCOPE: NO BACKEND AUTH)

**Date:** 2026-12-21  
**Project Root:** `D:\PROGRAMING FILE\Arogyaone`  
**Audit Scope:** FastAPI architecture, Phase 1–7B reports, environment configuration, RLS/DB setup, installed dependencies, LLM credential availability, and frontend CORS integration requirements  
**Security Rule:** Zero credential values were printed, logged, or transmitted during inspection. Authentication/JWT verification is explicitly excluded from backend Phase 8 per architectural direction (handled independently by the frontend).

---

## 1. Existing Backend & Phase 1–7B Architecture Status

- **Framework & Runtime:** FastAPI `0.168.3`, Pydantic `2.14.4`, `pydantic-settings 2.16.4`, SQLAlchemy `2.1.10`, Alembic `1.20.1` (`ce1c86df94c5`), `psycopg 3.3.10`, `httpx 0.29.0` running on Python `3.13.15` (`backend/.venv`).
- **Database & RLS:** Supabase PostgreSQL `17.12` (Session Pooler, `sslmode=require`) with `17` tables (`10` dataset tables holding `5,254` reconciled rows + `7` empty Phase 7B clinical governance tables), all protected by `ENABLE ROW LEVEL SECURITY` and `REVOKE ALL` from `PUBLIC`, `anon`, and `authenticated`.
- **Implemented Public APIs (`/api/v1/*`):**
  - Core discovery & reference catalogs: `/facilities`, `/facilities/facets`, `/professionals`, `/services`, `/diagnostic-prices`, `/procedure-prices`, `/medicines`, `/sources`, `/meta/summary`
  - Search & suggestions: `/search/suggestions` (`pg_trgm`)
  - Analytical computations: `POST /api/v1/cost-estimates`, `POST /api/v1/comparisons/facilities`
  - Clinical navigation (fail-closed): `POST /api/v1/navigation/specialty-recommendations` (returns `503 CLINICAL_ROUTING_NOT_CONFIGURED` until verified, clinician-approved mappings exist)
- **Authentication Scope:** Intentionally excluded from the backend. Frontend applications handle login, signup, and session UX independently and do not send JWTs to access Arogyaone backend endpoints.

---

## 2. Environment & Credential Inspection (Key Names Only)

Inspected key names present in `backend/.env` and host process environment variables:

- **Configured keys in `backend/.env`:**
  `APP_NAME`, `APP_VERSION`, `ENVIRONMENT`, `DEBUG`, `API_V1_PREFIX`, `CORS_ORIGINS`, `LOG_LEVEL`, `DATABASE_URL`
- **AI Provider Credentials:** **NOT CONFIGURED**
  - Checked for provider credentials (`GEMINI_API_KEY`, `GOOGLE_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GROQ_API_KEY`, `OPENROUTER_API_KEY`, `AI_PROVIDER_API_KEY`). None exist in `backend/.env` or environment variables.

---

## 3. AI Provider & Dependency Audit

| Dimension | Current Finding | Phase 8 Architecture Decision |
| :--- | :--- | :--- |
| **Installed LLM SDKs** | None previously installed (`requirements.txt` contains `httpx==0.29.0` and FastAPI/SQLAlchemy/Pydantic stack; no `langchain`, `langgraph`, `openai`, `anthropic`, or `google-genai`) | Install official direct **Google Gemini SDK (`google-genai`)** (no LangChain/LangGraph) behind a clean `AIProviderAdapter` boundary with central config (`AI_PROVIDER`, `AI_MODEL`, `AI_API_KEY`, `AI_TIMEOUT_SECONDS`, `AI_MAX_INPUT_CHARS`, `AI_MAX_OUTPUT_TOKENS`, `AI_MAX_TOOL_ROUNDS`, `ASSISTANT_ENABLED`). |
| **Credential Availability** | Missing (`AI_API_KEY` unset) | Keep assistant fail-closed: return HTTP `503` with `error.code = "AI_PROVIDER_NOT_CONFIGURED"` and zero simulated AI responses when unconfigured or disabled. |
| **Provider Limits & Timeouts** | Not previously configured | Add explicit `ai_timeout_seconds`, `ai_max_input_chars`, `ai_max_output_tokens`, and single-turn bounded tool-round loop (`MAX_TOOL_ROUNDS = 4`). |
| **Testing Strategy** | No paid API calls allowed in automated suite | Test all provider success, timeout, rate-limit (`429`), malformed response, and missing-credential paths using isolated adapter doubles/mocks. |

---

## 4. Grounded Retrieval, CORS & Clinical Safety Prerequisites

1. **Strict Read-Only Tool Allow-List:** Expose only 9 deterministic Python service wrappers (`search_facilities`, `search_professionals`, `search_services`, `search_diagnostic_prices`, `search_procedure_prices`, `search_medicines`, `estimate_reference_cost`, `compare_facilities`, `get_source_information`) — zero raw SQL, zero write tools, zero Phase 7 activation.
2. **Untrusted Input & Prompt-Injection Isolation:** System instructions explicitly treat user prompts and database text fields as untrusted data; server-side Pydantic validation checks all tool names and arguments; AI never computes prices or rankings independently and never overrides DB flags (`is_price_missing`, `is_zero_mrp`, `is_deleted_or_cross_ref`, `patient_payable_total: null`, `ranking_applied: false`).
3. **Clinical Safety & Privacy:** Refuse diagnosis, differential diagnosis, treatment plans, prescriptions, dosages, severity scoring, emergency classification, or unverified symptom-to-specialty routing. Keep `/api/v1/assistant/chat` stateless with zero conversation or raw symptom persistence and redact secrets/keys from structured logs.
4. **Frontend Integration & CORS:** Expose predictable OpenAPI/Swagger schemas, environment-configurable `CORS_ORIGINS` (defaulting locally to ports `3000` and `5173`), real database JSON examples, and documented frontend environment variables without any backend JWT flow.
