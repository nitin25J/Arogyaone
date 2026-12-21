# AROGYAONE — PHASE 8: GEMINI FALLBACK PRE-IMPLEMENTATION AUDIT

**Project Root:** `D:\PROGRAMING FILE\Arogyaone`  
**Backend Path:** `D:\PROGRAMING FILE\Arogyaone\backend`  
**Audit Date:** 2026-12-21  
**Primary Model:** `gemini-helium` (`models/gemini-helium`)  
**Proposed Fallback Model:** `gemini-3.5-flash-lite` (`models/gemini-3.5-flash-lite`)

---

## 1. Existing Architecture Inspection

Reviewed existing Phase 8 files:
- [config.py](file:///D:/PROGRAMING%20FILE/Arogyaone/backend/app/core/config.py): Uses Pydantic `BaseSettings` with `ai_provider="gemini"`, `ai_model="gemini-helium"`, `ai_api_key: SecretStr | None`, `ai_timeout_seconds=60.0`, `ai_max_input_chars=1000`, `ai_max_output_tokens=2048`, `ai_max_tool_rounds=4`, `ai_thinking_level="MINIMAL"`. Currently has **no** fallback model settings (`ai_fallback_model`, `ai_fallback_enabled`).
- [ai_provider.py](file:///D:/PROGRAMING%20FILE/Arogyaone/backend/app/services/ai_provider.py): Implements `GeminiProviderAdapter` using `google-genai` SDK (`3.12.0`). Passes `ThinkingConfig(thinking_level=ThinkingLevel(self._thinking_level))` cleanly. Currently raises `AppException(429, "AI_PROVIDER_RATE_LIMITED", ...)` on any HTTP `429` without inspecting Google's structured error details (`quotaId`, `quotaMetric`, project-wide vs. model-specific quota) and without attempting a single-hop fallback.
- [assistant_service.py](file:///D:/PROGRAMING%20FILE/Arogyaone/backend/app/services/assistant_service.py): Executes up to `ai_max_tool_rounds` against `AIProviderAdapter.generate_turn(...)`, appends `turn.raw_model_content` (`candidates[0].content`) and `Part.from_function_response(...)` to `contents`, accumulates allow-listed retrieval evidence in `RetrievalAccumulator`, and serializes [AssistantChatResponse](file:///D:/PROGRAMING%20FILE/Arogyaone/backend/app/schemas/assistant.py).
- [GEMINI_LIVE_ACTIVATION_REPORT.md](file:///D:/PROGRAMING%20FILE/Arogyaone/reports/phase_8/GEMINI_LIVE_ACTIVATION_REPORT.md): Confirms `gemini-helium` was verified live before hitting Free Tier daily quota (`20` RPD, `GenerateRequestsPerDayPerProjectPerModel-FreeTier`).

---

## 2. Live Model Catalogue & Accessibility Audit (Same Existing `AI_API_KEY`)

Queried Google's live model catalog via `client.models.list()` and `client.models.get(...)` (`34` total models returned):

| Field | Primary Model (`gemini-helium`) | Fallback Model (`gemini-3.5-flash-lite`) |
|---|---|---|
| Exact Resource Name | `models/gemini-helium` | `models/gemini-3.5-flash-lite` |
| Display Name | `Gemini Helium` | `Gemini 3.5 Flash Lite` |
| Version | `3.0` | `3.5-flash-lite-07-2026` |
| Direct `models.get()` Access | Accessible (`FOUND`) | Accessible (`FOUND`) |
| Input Token Limit | `1,048,576` | `1,048,576` |
| Output Token Limit | `65,536` | `65,536` |
| Supported Actions | `generateContent`, `countTokens`, `batchGenerateContent` | `generateContent`, `countTokens`, `createCachedContent`, `batchGenerateContent` |
| Thinking Support | `true` (`thinking_level` enum) | `true` (`thinking_level` enum) |

*Note:* `models/gemini-3.5-flash` also exists in the catalog (`3.5-flash-05-2026`) and is **explicitly excluded** per Phase 8 requirements.

---

## 3. Live Capability Verification

| Capability | `gemini-helium` | `gemini-3.5-flash-lite` |
|---|---|---|
| Direct Generation (`generateContent`) | Verified earlier (`HTTP 200 OK`) | Verified (`HTTP 200 OK`) |
| Function Calling (Default Thinking) | Verified (`HTTP 200 OK`) | Verified (`HTTP 200 OK`: `search_facilities(district="Bhopal")`) |
| Function Calling (`thinking_level="MINIMAL"`) | Configured via `ThinkingConfig`; prior live check pre-remediation passed, post-remediation queued by 429 | Verified (`HTTP 200 OK`: `search_facilities(district="Bhopal")`) |
| Structured JSON (`response_mime_type` + `response_schema`) | Verified locally; live probe quota-blocked (`429`) | Verified live (`HTTP 200 OK`: `{"status": "ok", "model": "gemini-3.5-flash-lite"}`) |
| All 9 Retrieval Tools | Shared backend layer (`assistant_retrieval.py`) | Compatible with identical `build_gemini_tool_declarations()` schema |

---

## 4. Quota, Pricing & Multi-Turn Compatibility Findings

1. **Quota & Pricing Characteristics:**
   - **Primary (`gemini-helium`):** Observed live Google AI Studio Free Tier quota limit of **`20` requests/day** (`GenerateRequestsPerDayPerProjectPerModel-FreeTier`).
   - **Fallback (`gemini-3.5-flash-lite`):** Documented Google AI Studio Paid Tier rate of `$0.30 / 1M` input tokens and `$2.50 / 1M` output tokens (including thinking tokens), with Free Tier access subject to Google AI Studio project limits. Fallback quotas are **not unlimited** and may share project-level limits depending on Google's backend enforcement.
2. **Quota Error Classification Requirement (HTTP 429 Distinction):**
   - Google `ClientError(429)` payloads include `status` (`RESOURCE_EXHAUSTED`), `details` (`QuotaFailure.violations` with `quotaId`, `quotaMetric`, `quotaDimensions` including `model`), and `RetryInfo`.
   - Model-specific quota indicators (`quotaDimensions.model`, `PerModel` in `quotaId`, or `limit: 0` / daily/RPM/TPM exhaustion tied to the requested model) are **eligible** for single-request fallback to `gemini-3.5-flash-lite`.
   - Project-wide / billing / auth / invalid-argument / safety / unrelated errors (`400`, `401`, `403`, `404`, `500`, `502`, `503`, `504`, network failures, or 429 violations explicitly lacking model scope and indicating billing/project-wide suspension/access denial) must **not** trigger fallback.
3. **Multi-Turn Tool History Preservation (`contents`):**
   - Because both `gemini-helium` and `gemini-3.5-flash-lite` run on the same `google-genai` `Content`/`Part` schema, existing `contents` preserve exact user prompt, `raw_model_content` (`function_call` parts), and `Part.from_function_response(...)` database retrieval outputs without repeating already-executed DB queries.
   - Only the failing `generate_content` call is retried once on `gemini-3.5-flash-lite` during that turn, preserving `ai_max_tool_rounds` and `RetrievalAccumulator` state.

---

## 5. Pre-Implementation Decision & Design Summary

- **Readiness Verdict:** **APPROVED TO IMPLEMENT** — both `gemini-helium` and `gemini-3.5-flash-lite` exist, are accessible with the single configured `AI_API_KEY`, and support function calling, structured output, and `ThinkingConfig(thinking_level="MINIMAL")`.
- **Planned Implementation Scope:**
  1. Extend centralized `Settings` in `config.py` and `.env.example` with `ai_fallback_model="gemini-3.5-flash-lite"` and `ai_fallback_enabled=True`.
  2. Add structured Google `429` error classifier + single-attempt request-level fallback inside `GeminiProviderAdapter` / `assistant_service.py` while keeping `primary_model` pinned to `gemini-helium`.
  3. Preserve completed multi-step `contents` and `RetrievalAccumulator` across fallback without duplicate tool executions.
  4. Expose safe operational metadata on `AssistantChatResponse` (primary model, model actually used, `fallback_used`, `fallback_reason`, `provider_attempts`, `provider_status`).
  5. Document changes in `API_CONTRACT_V1.md`, `GEMINI_LIVE_ACTIVATION_REPORT.md`, and `GEMINI_FALLBACK_VERIFICATION_REPORT.md`.
