# AROGYAONE — FRONTEND API INTEGRATION & HANDOFF GUIDE

**API Title:** Arogyaone API (`0.1.0`, OpenAPI `3.1.0`)  
**Interactive Docs (Local):** `http://127.0.0.1:8000/docs` | `http://127.0.0.1:8000/redoc` | `http://127.0.0.1:8000/openapi.json`  
**Total Registered Endpoints:** `23` routes across `23` paths  
**Authentication Model:** **None (Stateless Public API).** The frontend independently owns login, signup, logout, and user sessions. Do **not** attach backend JWT requirements to Arogyaone API requests.

---

## 1. Base URL & Environment Variables

Recommended frontend environment variable:
- **Vite:** `VITE_API_BASE_URL=http://127.0.0.1:8000` (production: `https://<your-render-service>.onrender.com`)
- **Next.js:** `NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000`

Local backend startup (from `backend/`):
```powershell
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
```

### CORS Configuration
Configured via backend `CORS_ORIGINS` env var (`allow_credentials=False`).
- **Default Allowed Origins:** `http://localhost:3000`, `http://127.0.0.1:3000`, `http://localhost:5173`, `http://127.0.0.1:5173`
- **Add Production Origin:** Set `CORS_ORIGINS` to include the deployed frontend origin (comma-separated or JSON array).
- **Exposed Response Headers:** `X-Request-ID`, `Retry-After`, `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`

---

## 2. Global Contracts, Errors & Rate Limits

### Rate-Limit Tiers (Per-Client IP, Sliding 60s Window)

| Bucket | Limit / 60s | Endpoints |
|---|---|---|
| Exempt | Unlimited | `GET /health`, `GET /health/live`, all `OPTIONS` preflight requests |
| `assistant` | `10` | `POST /api/v1/assistant/chat` |
| `compute` | `30` | `POST /api/v1/cost-estimates`, `POST /api/v1/comparisons/facilities`, `POST /api/v1/navigation/specialty-recommendations`, `GET /api/v1/search/suggestions`, `GET /api/v1/meta/summary` |
| `default` | `60` | All other endpoints (including invalid/unknown `/api/v1/*` paths) |

### Standard Error Envelope (`400`, `404`, `422`, `429`, `500`, `502`, `503`, `504`)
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
Every HTTP response (except CORS `OPTIONS`) includes `X-Request-ID`. Clients may optionally supply a safe `X-Request-ID` (`^[A-Za-z0-9._-]{1,64}$`) for end-to-end tracing.

### Paginated Collection Envelope
```json
{
  "items": [],
  "pagination": {
    "page": 1,
    "page_size": 20,
    "total_items": 14,
    "total_pages": 1,
    "has_next": false,
    "has_prev": false
  },
  "meta": {
    "source_ids": ["SRC_HOSP_MP"],
    "notice": null
  }
}
```
`page >= 1` (default `1`), `1 <= page_size <= 100` (default `20`).

---

## 3. Complete Endpoint Reference (`23` Routes)

### Health & Metadata
| Method | Exact Path | Params / Body | Success | Errors | Bucket |
|---|---|---|---|---|---|
| `GET` | `/health/live` | — | `200` (`status`, `application`, `version`) | `422`, `500` | Exempt |
| `GET` | `/health` | — | `200` (`database: "connected"`) | `503` (`disconnected`) | Exempt |
| `GET` | `/api/v1/meta/summary` | — | `200` (`counts`, `coverage`) | `429`, `500`, `503` | `compute` |
| `GET` | `/api/v1/sources` | `q` (opt) | `200` (`items`, `total_sources`) | `429`, `500` | `default` |
| `GET` | `/api/v1/sources/{source_id}` | path `source_id` | `200` (`SourceItem`) | `404`, `429` | `default` |

### Facilities & Search
| Method | Exact Path | Params / Body | Success | Errors | Bucket |
|---|---|---|---|---|---|
| `GET` | `/api/v1/facilities` | `q`, `district`, `state`, `hospital_type`, `empanelment_type`, `specialty_code` (repeatable), `has_upgrades`, `sort_by` (`relevance\|hospital_name\|district\|source_serial_no`), `sort_order`, `page`, `page_size` | `200` (paginated) | `422`, `429` | `default` |
| `GET` | `/api/v1/facilities/facets` | — | `200` (`districts`, `states`, `hospital_types`, `empanelment_types`, `specialty_codes`) | `429` | `default` |
| `GET` | `/api/v1/facilities/{hospital_id}` | path `hospital_id` | `200` (`FacilityDetail`) | `404`, `429` | `default` |
| `GET` | `/api/v1/search/suggestions` | `q`, `entity_type` (repeatable: `facility\|professional\|service\|procedure\|medicine`), `limit` (`1–25`, default `10`) | `200` (`query`, `items`, `total`) | `422`, `429` | `compute` |

### Healthcare Professionals & Medical Services
| Method | Exact Path | Params / Body | Success | Errors | Bucket |
|---|---|---|---|---|---|
| `GET` | `/api/v1/professionals` | `q`, `category`, `registering_council`, `registration_year_min`, `registration_year_max`, `sort_by`, `sort_order`, `page`, `page_size` | `200` (paginated) | `400`, `422`, `429` | `default` |
| `GET` | `/api/v1/professionals/{doctor_id}` | path `doctor_id` | `200` (`ProfessionalDetail`) | `404`, `429` | `default` |
| `GET` | `/api/v1/services` | `q`, `service_type`, `category`, `sort_by`, `sort_order`, `page`, `page_size` | `200` (paginated) | `422`, `429` | `default` |
| `GET` | `/api/v1/services/{service_id}` | path `service_id` | `200` (`MedicalServiceDetail`) | `404`, `429` | `default` |

### Reference Pricing (Diagnostics, Procedures & Medicines)
| Method | Exact Path | Params / Body | Success | Errors | Bucket |
|---|---|---|---|---|---|
| `GET` | `/api/v1/diagnostic-prices` | `q`, `service_type`, `category`, `price_min`, `price_max`, `exclude_missing_price`, `sort_by`, `sort_order`, `page`, `page_size` | `200` (paginated) | `400`, `422`, `429` | `default` |
| `GET` | `/api/v1/diagnostic-prices/{diagnostic_id}` | path `diagnostic_id` | `200` (`DiagnosticPriceDetail`) | `404`, `429` | `default` |
| `GET` | `/api/v1/procedure-prices` | `q`, `section`, `include_deleted` (default `false`), `non_nabh_max`, `nabh_max`, `sort_by`, `sort_order`, `page`, `page_size` | `200` (paginated) | `422`, `429` | `default` |
| `GET` | `/api/v1/procedure-prices/{procedure_id}` | path `procedure_id` | `200` (`ProcedurePriceDetail`) | `404`, `429` | `default` |
| `GET` | `/api/v1/medicines` | `q`, `exclude_zero_mrp` (default `false`), `mrp_min`, `mrp_max`, `sort_by`, `sort_order`, `page`, `page_size` | `200` (paginated) | `400`, `422`, `429` | `default` |
| `GET` | `/api/v1/medicines/{drug_code}` | path `drug_code` (int) | `200` (`MedicinePriceDetail`) | `404`, `429` | `default` |

### Cost Estimation, Comparison, Clinical Navigation & AI Assistant
| Method | Exact Path | Body Schema | Success | Errors | Bucket |
|---|---|---|---|---|---|
| `POST` | `/api/v1/cost-estimates` | `CostEstimateRequest` (`1–50` items; `item_type`: `diagnostic\|procedure\|medicine`, `item_id`, `quantity`, optional `procedure_rate_basis`: `nabh\|non_nabh\|both`) | `200` (`CostEstimateResponse`) | `404`, `422`, `429` | `compute` |
| `POST` | `/api/v1/comparisons/facilities` | `FacilityComparisonRequest` (`2–5` unique `hospital_ids`) | `200` (`FacilityComparisonResponse`) | `400` (dup), `404`, `422`, `429` | `compute` |
| `POST` | `/api/v1/navigation/specialty-recommendations` | `SpecialtyRecommendationRequest` (`symptoms`: `1–10`, `language`, `population_context`) | `200` (only when approved mappings exist) | **`503 CLINICAL_ROUTING_NOT_CONFIGURED`**, `422`, `429` | `compute` |
| `POST` | `/api/v1/assistant/chat` | `AssistantChatRequest` (`message`: `2–1000` chars enforced by `AI_MAX_INPUT_CHARS`, optional `language`; `extra="forbid"` rejects `conversation_id`) | `200` (`AssistantChatResponse` incl. `provider_metadata`) | `422`, `429`, `502`, `503`, `504` | `assistant` |

---

## 4. Mandatory Data-Integrity Rules for Frontend UI

1. **Missing Coordinates & Addresses:** All `233` hospitals currently have `address: null`, `pin_code: null`, `latitude: null`, `longitude: null`, and `has_coordinates: false`. Do **not** render fake map pins or distance filters.
2. **No Doctor-Hospital Links or Accreditations:** `affiliations_available: false` and `accreditations_available: false` (`0` rows). Do **not** label doctors as working at specific hospitals or infer NABH/NABL accreditation from CGHS rates.
3. **Opaque Specialty Codes:** Display raw codes (`M1`, `S1`, etc., `53` total) without inventing clinical meanings.
4. **Missing Diagnostic Price:** `DIAG_0042` (`VITAMIN D`) has `price: null`, `is_price_missing: true`, `price_status: "not_listed"`. Never display `₹0`.
5. **Deleted/Cross-Referenced CGHS Procedures:** `28` of `1,856` procedures are excluded by default (`1,828` active). Pass `include_deleted=true` only when showing archived rows.
6. **Zero-MRP PMBI Medicines (`353` of `2,453`):** `is_zero_mrp: true` / `availability_status: "zero_mrp_not_published"` means MRP is **not published**, **never** that the medicine is free. Display the returned `mrp_notice` / `warnings`.
7. **Cost Estimates & Comparisons:** Keep diagnostic, CGHS non-NABH, CGHS NABH, and PMBI MRP subtotals separate; `patient_payable_total` is `null` by design, and `ranking_applied` is always `false`.
8. **AI Assistant (`provider_metadata` & Safety):**
   - `request_status` can be `"answered"`, `"insufficient_evidence"`, or `"clinical_boundary_refusal"`.
   - `provider_metadata` exposes `primary_model`, `model_used`, `fallback_model`, `fallback_used`, `fallback_reason`, `provider_status`, and `provider_attempts`.
   - When `gemini-helium` hits model-specific `429` quota exhaustion, the backend automatically retries **once** on `gemini-3.5-flash-lite` for that request.
   - Surface the returned `disclaimer`, `sources`, `pricing_scopes`, and `unavailable_data_notices` clearly in the UI.
9. **Clinical Navigation Disabled:** Treat `503 CLINICAL_ROUTING_NOT_CONFIGURED` as an expected fail-closed state (not a crash) until clinician-approved mappings are loaded.
10. **Cost-Estimate Cap Note:** REST `POST /api/v1/cost-estimates` allows up to `50` items; the AI assistant tool caps LLM-triggered estimates at `25` items.

---

## 5. Minimal Live Response Snapshots

### `GET /api/v1/meta/summary` (Live Supabase)
```json
{
  "counts": {
    "hospitals": 233,
    "professionals": 156,
    "medical_services": 159,
    "diagnostic_prices": 159,
    "procedure_prices": 1856,
    "active_procedure_prices": 1828,
    "medicine_prices": 2453,
    "priced_medicines": 2100,
    "zero_mrp_medicines": 353,
    "affiliations": 0,
    "accreditations": 0,
    "sources": 5
  },
  "coverage": {
    "hospital_states": ["MADHYA PRADESH"],
    "hospital_districts_count": 22,
    "facilities_with_coordinates": 0,
    "affiliations_available": false,
    "accreditations_available": false
  }
}
```

### TypeScript Fetch Client Helper
```ts
const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000";

export async function arogyaFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });
  const body = await res.json();
  if (!res.ok) {
    const err = body?.error;
    throw new Error(
      err ? `[${err.code}] ${err.message} (request_id: ${err.request_id})` : `HTTP ${res.status}`
    );
  }
  return body as T;
}
```
