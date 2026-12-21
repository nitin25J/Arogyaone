# AROGYAONE — PHASE 8: AUTOMATIC GEMINI MODEL FALLBACK VERIFICATION REPORT

**Project Root:** `D:\PROGRAMING FILE\Arogyaone`  
**Backend Path:** `D:\PROGRAMING FILE\Arogyaone\backend`  
**Verification Date:** 2026-12-21  
**Primary Model:** `gemini-helium` (`models/gemini-helium`)  
**Fallback Model:** `gemini-3.5-flash-lite` (`models/gemini-3.5-flash-lite`)

---

## 1. Model-List Availability & Accessibility (Single `AI_API_KEY`)

Queried Google's live model catalog via `client.models.list()` and `client.models.get(...)` using the single configured `AI_API_KEY` (`34` total models returned; zero second key or project used):

| Check | Result | Verified Resource Details |
|---|---|---|
| Google `models.list()` access | `PASS` (`34` models) | Includes `models/gemini-helium` and `models/gemini-3.5-flash-lite` (`models/gemini-3.5-flash` explicitly excluded) |
| Primary model availability (`gemini-helium`) | `FOUND` | `name: "models/gemini-helium"`, `version: "3.0"`, `input_token_limit: 1048576`, `output_token_limit: 65536`, `supported_actions: ["generateContent", "countTokens", "batchGenerateContent"]`, `thinking: true` |
| Fallback model availability (`gemini-3.5-flash-lite`) | `FOUND` | `name: "models/gemini-3.5-flash-lite"`, `version: "3.5-flash-lite-07-2026"`, `input_token_limit: 1048576`, `output_token_limit: 65536`, `supported_actions: ["generateContent", "countTokens", "createCachedContent", "batchGenerateContent"]`, `thinking: true` |

---

## 2. Primary Model Live Verification (`gemini-helium`)

- **Confirmed Live Earlier Before Daily Quota Exhaustion:**
  - Direct generation (`HTTP 200 OK`): `"Arogyaone model connectivity is confirmed and active."`
  - Native function calling (`HTTP 200 OK`): returned `search_facilities(district="Bhopal", limit=10)`.
  - Grounded `POST /api/v1/assistant/chat` flows (`HTTP 200 OK`, `request_status: "answered"`):
    1. Hospital discovery + missing coordinates/address (`HOSP23G100126`, `HOSP23G77495`, `SRC_HOSP_MP`).
    2. Missing diagnostic price (`DIAG_0042` `not_listed` + `DIAG_0041` INR 3,500, `SRC_DIAG_LIST`).
    3. CGHS Bhopal procedure rates (`CGHS_0001`, `CGHS_0002`, `SRC_CGHS_BPL`).
- **Blocked by Current Daily Quota:** Post-remediation direct `response_schema` probe on `gemini-helium` hit Free Tier `429 RESOURCE_EXHAUSTED` (`GenerateRequestsPerDayPerProjectPerModel-FreeTier`, limit `20` RPD), and live `thinking_level="MINIMAL"` single-turn Helium execution awaits quota reset (local `GenerateContentConfig` with `thinking_level=MINIMAL` and `thinking_budget=None` passed unit verification).

---

## 3. Fallback Model Live Verification (`gemini-3.5-flash-lite`)

All capability checks on `gemini-3.5-flash-lite` succeeded live using the existing `AI_API_KEY`:

| Verification Check | Observed Result |
|---|---|
| Live function calling (default thinking) | `HTTP 200 OK` — returned `search_facilities(district="Bhopal")` |
| Live function calling (`thinking_level="MINIMAL"`) | `HTTP 200 OK` — returned `search_facilities(district="Bhopal")` |
| Live structured JSON output (`response_mime_type` + `response_schema`) | `HTTP 200 OK` — returned `'{\n  "status": "ok",\n  "model": "gemini-3.5-flash-lite"\n}'` |
| Shared 9 allow-listed retrieval tools | Verified identical Pydantic JSON tool schema & live Supabase execution |

---

## 4. Actual Live Fallback Verification (`POST /api/v1/assistant/chat`)

Because `gemini-helium` was already in natural Free Tier daily quota exhaustion (`429 RESOURCE_EXHAUSTED`), one single genuine end-to-end request to `POST /api/v1/assistant/chat` was executed against live Google APIs + live Supabase PostgreSQL:

- **Request:** `"What are the CGHS NABH and non-NABH rates for Consultation OPD in Bhopal?"`
- **Observed Live Execution Sequence (`request_id: req_deda1024b33b`):**
  1. `POST https://generativelanguage.googleapis.com/v1/models/gemini-helium:generateContent` -> `HTTP 429 Too Many Requests` (`GenerateRequestsPerDayPerProjectPerModel-FreeTier`, `quotaDimensions.model="gemini-helium"`).
  2. Classifier (`classify_gemini_quota_error`) verified `model_daily_quota_exhausted` and avoided rejecting Google's boilerplate `"please check your plan and billing details"` text.
  3. Backend logged: `Primary model gemini-helium hit model_daily_quota_exhausted; falling back once to gemini-3.5-flash-lite` and retried that request **once** on `gemini-3.5-flash-lite`.
  4. `gemini-3.5-flash-lite` turn 1 (`HTTP 200 OK`) invoked `search_procedure_prices(q="Consultation OPD", include_deleted=false, limit=5)` against live Supabase PostgreSQL (`2` records: `CGHS_0001`, `CGHS_0002`, `SRC_CGHS_BPL`).
  5. `gemini-3.5-flash-lite` turn 2 (`HTTP 200 OK`) returned grounded synthesis in **`7657.99 ms`** total.
- **Sanitized Live Response Metadata & Answer:**
  ```json
  {
    "request_status": "answered",
    "assistant_message": "According to the CGHS Bhopal reference rates, the rates for **Consultation OPD** are:\n\n* **NABH Rate:** ₹350\n* **Non-NABH Rate:** ₹350\n\n*(Note: These are reference rates and do not represent specific hospital quotations.)*",
    "provider_metadata": {
      "primary_model": "gemini-helium",
      "model_used": "gemini-3.5-flash-lite",
      "fallback_model": "gemini-3.5-flash-lite",
      "fallback_used": true,
      "fallback_reason": "model_daily_quota_exhausted",
      "provider_status": "fallback_succeeded",
      "provider_attempts": 3
    }
  }
  ```
- **Also Observed During Sandbox Policy Check:** A `HTTP 403 Forbidden` failure on `gemini-helium` did **not** trigger fallback and returned standardized `502 AI_PROVIDER_ERROR` directly.

---

## 5. Automated Mocked Fallback & Multi-Step History-Preservation Tests

All **67** automated Phase 1–8 tests passed after final edits (`pytest -v`: **`67 passed in 8.41s`**), including dedicated fallback and error-classification coverage in [test_assistant.py](file:///D:/PROGRAMING%20FILE/Arogyaone/backend/tests/test_assistant.py):

| Test Case / Scenario | Verification Focus | Status |
|---|---|---|
| `test_quota_error_classification_and_ineligible_errors` | Verifies `429` RPD (`PerModel` + Google Free-Tier message), `429` RPM, and `429` TPM classify as eligible; verifies project-wide `429`, `401`, `403`, `400`, `404`, and `503` NEVER invoke `gemini-3.5-flash-lite` | `PASSED` |
| `test_automatic_model_fallback_multistep_preservation_and_exhaustion` (Scenario A) | Round 1 `gemini-helium` executes `search_facilities`; Round 2 `gemini-helium` fails with model-specific `429`; fallback `gemini-3.5-flash-lite` receives preserved 3-part `contents` history (`user` + `function_call` + `function_response`), hits DB retrieval cache (`list_fac_calls == 1`, zero duplicate DB execution), and completes cleanly (`provider_attempts == 4`); verifies subsequent request restarts on `gemini-helium` | `PASSED` |
| `test_automatic_model_fallback_multistep_preservation_and_exhaustion` (Scenario B) | Both `gemini-helium` and `gemini-3.5-flash-lite` fail quota -> single attempt each (`["gemini-helium", "gemini-3.5-flash-lite"]`), returns `503 AI_PROVIDER_UNAVAILABLE` with safe `details.fallback_attempted=true` and zero fake answer | `PASSED` |
| `test_automatic_model_fallback_multistep_preservation_and_exhaustion` (Scenario C) | `AI_FALLBACK_ENABLED=false` -> `gemini-helium` `429` returns `429 AI_PROVIDER_RATE_LIMITED` without invoking `gemini-3.5-flash-lite` | `PASSED` |
| `test_remaining_five_grounded_chat_flows_with_mocked_provider` | Professional search, zero-MRP medicine, cost estimation, facility comparison, and source provenance verified via mocked provider + local DB fixtures | `PASSED` |
| Remaining Phase 1–8 regression (`59` tests) | Health, ingestion, schema, pg_trgm search, estimation, comparison, Phase 7 clinical fail-closed `503`, and secret redaction | `PASSED` |

---

## 6. Architecture Changes Summary

- [config.py](file:///D:/PROGRAMING%20FILE/Arogyaone/backend/app/core/config.py) & [`.env.example`](file:///D:/PROGRAMING%20FILE/Arogyaone/backend/.env.example): Added `ai_fallback_enabled: bool = True` and `ai_fallback_model: str | None = "gemini-3.5-flash-lite"`.
- [ai_provider.py](file:///D:/PROGRAMING%20FILE/Arogyaone/backend/app/services/ai_provider.py): Added `classify_gemini_quota_error(...)`, `ModelQuotaExhaustedError`, and `model_override` support on `GeminiProviderAdapter.generate_turn(...)`.
- [assistant_service.py](file:///D:/PROGRAMING%20FILE/Arogyaone/backend/app/services/assistant_service.py): Implemented single-attempt request-level fallback loop, `completed_tool_cache` (preventing duplicate DB tool execution across fallback), sanitized `503 AI_PROVIDER_UNAVAILABLE` on dual failure, and safe operational logging.
- [assistant.py](file:///D:/PROGRAMING%20FILE/Arogyaone/backend/app/schemas/assistant.py) & [API_CONTRACT_V1.md](file:///D:/PROGRAMING%20FILE/Arogyaone/documentation/API_CONTRACT_V1.md): Added additive `provider_metadata` (`AssistantProviderMetadata`) documenting `primary_model`, `model_used`, `fallback_model`, `fallback_used`, `fallback_reason`, `provider_status`, and `provider_attempts`.

---

## 7. Quota, Billing Limitations & Remaining Blockers

1. **Primary Model Free-Tier Daily Limit (`gemini-helium`):** Google AI Studio Free Tier enforces `20` `generateContent` requests/day (`GenerateRequestsPerDayPerProjectPerModel-FreeTier`). Because `gemini-helium`'s daily quota was already exhausted, **live single-request `gemini-helium` execution with `thinking_level="MINIMAL"`** and **live `gemini-helium` `response_schema` structured output** could not run live during this pass and await the daily quota reset (or billing upgrade).
2. **Fallback Quota Subject to Project Limits (`gemini-3.5-flash-lite`):** Paid Tier pricing is `$0.30 / 1M` input tokens and `$2.50 / 1M` output tokens (including thinking tokens), while Free Tier carries project-level RPM/RPD caps. Under sustained heavy load, fallback quota can also exhaust cleanly into `503 AI_PROVIDER_UNAVAILABLE`.
3. **Live Coverage for Remaining 5 Chat Categories on Primary Model:** Professional search, zero-MRP medicine, cost estimation, facility comparison, and source provenance are verified across all 9 live Supabase retrieval tools and local/mocked integration tests, while live `gemini-helium`-synthesized chat responses for those 5 categories await quota reset (fallback `gemini-3.5-flash-lite` succeeded live on Consultation OPD).
