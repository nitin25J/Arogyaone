# AROGYAONE — PHASE 9B STEP 1: API RATE LIMITING IMPLEMENTATION REPORT

**Project Root:** `D:\PROGRAMING FILE\Arogyaone`  
**Backend Path:** `D:\PROGRAMING FILE\Arogyaone\backend`  
**Date:** 2026-12-21  
**Audit Finding Addressed:** Phase 9A `MED-03` (missing per-IP rate limiting on public endpoints, particularly `POST /api/v1/assistant/chat`)

---

## 1. Implementation Summary

Implemented a lightweight, zero-external-dependency, thread-safe, memory-bounded per-client IP sliding-window rate limiter as pure ASGI middleware in FastAPI.

- **No extra infrastructure or packages added** (uses Python stdlib `collections.OrderedDict`, `deque`, `ipaddress`, `threading`, `time` with existing FastAPI/Starlette).
- **No database schema changes, no dataset changes, no Git changes, and no unrelated service refactors.**
- **Zero interference with Gemini fallback, allow-listed tool execution, or Supabase retrieval** — rate limiting evaluates solely at request ingress before routing.

---

## 2. Files Changed / Created

| File | Action | Purpose |
|---|---|---|
| [rate_limit.py](file:///D:/PROGRAMING%20FILE/Arogyaone/backend/app/core/rate_limit.py) | Created | `SlidingWindowRateLimiter`, `classify_rate_limit_bucket`, `resolve_client_ip`, and pure-ASGI `RateLimitMiddleware` |
| [config.py](file:///D:/PROGRAMING%20FILE/Arogyaone/backend/app/core/config.py) | Modified | Added centralized rate-limit settings and CIDR list validator |
| [main.py](file:///D:/PROGRAMING%20FILE/Arogyaone/backend/app/main.py) | Modified | Registered `RateLimitMiddleware` inside `create_app`, attached `application.state.rate_limiter`, and exposed `Retry-After` and `X-RateLimit-*` CORS headers |
| [`.env.example`](file:///D:/PROGRAMING%20FILE/Arogyaone/backend/.env.example) | Modified | Documented all `RATE_LIMIT_*` environment variables |
| [conftest.py](file:///D:/PROGRAMING%20FILE/Arogyaone/backend/tests/conftest.py) | Created | Autouse test fixture resetting `app.state.rate_limiter` between tests so strict production limits remain active without cross-test pollution |
| [test_rate_limit.py](file:///D:/PROGRAMING%20FILE/Arogyaone/backend/tests/test_rate_limit.py) | Created | 6 dedicated rate-limiting unit & integration tests |

---

## 3. Centralized Configuration & Bucket Design

| Environment Variable / Setting | Default | Bounds | Purpose |
|---|---|---|---|
| `RATE_LIMIT_ENABLED` | `true` | `bool` | Master enable/disable switch |
| `RATE_LIMIT_WINDOW_SECONDS` | `60` | `1–3600` | Sliding window duration |
| `RATE_LIMIT_DEFAULT_PER_WINDOW` | `60` | `1–10000` | Standard public routes (including invalid/unknown `/api/v1/*` paths) |
| `RATE_LIMIT_COMPUTE_PER_WINDOW` | `30` | `1–5000` | `POST /api/v1/cost-estimates`, `POST /api/v1/comparisons/facilities`, `POST /api/v1/navigation/specialty-recommendations`, `GET /api/v1/search/suggestions`, `GET /api/v1/meta/summary` |
| `RATE_LIMIT_ASSISTANT_PER_WINDOW` | `10` | `1–1000` | Stricter cap on `POST /api/v1/assistant/chat` |
| `RATE_LIMIT_MAX_TRACKED_CLIENTS` | `10000` | `10–200000` | Memory bound with stale-window pruning + LRU eviction |
| `RATE_LIMIT_TRUST_PROXY_HEADERS` | `false` | `bool` | Ignore `X-Forwarded-For` unless explicitly behind a trusted reverse proxy (e.g. Render) |
| `RATE_LIMIT_TRUSTED_PROXY_HOPS` | `1` | `1–5` | Reads proxy-appended hop right-to-left when trusting proxy headers |
| `RATE_LIMIT_TRUSTED_PROXY_CIDRS` | `[]` | CIDR list | Optional allowlist restricting which direct TCP peers may supply `X-Forwarded-For` |

### Exemptions
- `OPTIONS` CORS preflight requests.
- `/health` and `/health/live` platform liveness/readiness probes.

---

## 4. Middleware Order, Contract & Headers

Starlette executes middleware in reverse registration order:
`CORSMiddleware` -> `RequestContextMiddleware` -> `RateLimitMiddleware` -> FastAPI Router

- **Allowed responses** include `X-Request-ID`, `X-RateLimit-Limit`, `X-RateLimit-Remaining`, and `X-RateLimit-Reset`.
- **Rejected responses (`HTTP 429`)** conform strictly to the existing `ErrorResponse` envelope, carry `X-Request-ID`, `Retry-After`, and `X-RateLimit-*` headers, receive CORS headers for allowed origins, and log `status_code: 429` cleanly:
  ```json
  {
    "error": {
      "code": "RATE_LIMIT_EXCEEDED",
      "message": "Too many requests. Please retry after the rate-limit window resets.",
      "details": {
        "limit": 10,
        "window_seconds": 60,
        "retry_after_seconds": 42
      },
      "request_id": "req_..."
    }
  }
  ```

---

## 5. Security Considerations

1. **Proxy Header Spoofing Prevention:** Defaults to `rate_limit_trust_proxy_headers=False`, ignoring arbitrary client-supplied `X-Forwarded-For`. When enabled behind Render (`1` hop), parses valid IPs right-to-left (`len - trusted_proxy_hops`) so spoofed leftmost values cannot bypass limits; optional `rate_limit_trusted_proxy_cidrs` further restricts trusted direct TCP peers.
2. **Invalid-Request Bypass Prevention:** Runs before FastAPI routing and validation, so `422`, `400`, `404`, and `503` requests all consume bucket capacity.
3. **Memory-DoS Protection:** Stale-entry pruning plus `OrderedDict` LRU eviction strictly cap tracked windows at `rate_limit_max_tracked_clients`.
4. **No Sensitive Data Exposure:** Response bodies and headers never expose client IPs, internal exceptions, stack traces, API keys, or database credentials.

---

## 6. Actual Test Output

Executed in `D:\PROGRAMING FILE\Arogyaone\backend` using `.venv\Scripts\python.exe -m pytest -v`:

```text
73 passed in 6.11s
```

- **All `67` existing Phase 1–8 tests:** `PASSED`
- **All `6` new tests in [test_rate_limit.py](file:///D:/PROGRAMING%20FILE/Arogyaone/backend/tests/test_rate_limit.py):** `PASSED`
  - `test_rate_limit_config_defaults_and_env_overrides`
  - `test_bucket_classification_and_exemptions`
  - `test_requests_within_limit_succeed_and_exceeding_returns_contract_429`
  - `test_stricter_assistant_limit_and_invalid_requests_cannot_bypass`
  - `test_independent_clients_and_proxy_header_spoofing_protection`
  - `test_limiter_memory_bound_eviction`

---

## 7. Remaining Limitations

1. **Single-Process In-Memory State:** Limits are tracked per Uvicorn worker/instance. Running multiple horizontal replicas or multi-worker processes splits the effective per-IP budget (a shared store such as Redis or edge/CDN rate limiting should be evaluated if scaling horizontally beyond a single Render web worker).
2. **Render Proxy Configuration Pending Deployment:** When deploying behind Render in Phase 9B, set `RATE_LIMIT_TRUST_PROXY_HEADERS=true` (and confirm `RATE_LIMIT_TRUSTED_PROXY_HOPS` matches the exact number of reverse-proxy hops in front of Uvicorn).
3. **No Account-Level Quotas:** Because Arogyaone backend is intentionally stateless with no backend auth/JWT, limits are scoped per client IP rather than per authenticated user.
4. **Shared NAT / Hospital Networks:** Multiple users behind one public IP share the same per-IP budget; tune `RATE_LIMIT_*_PER_WINDOW` via environment variables if real-world traffic warrants adjustment.

*Phase 9B Step 1 complete. Stopping before the next Phase 9B task.*
