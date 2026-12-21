# AROGYAONE — REST API CONTRACT (v1.0 — Backend & Frontend Integration Guide)

**Version:** `0.1.0` (Updated for Phase 8 Grounded AI Assistant — Stateless, No Backend Auth)  
**Local Base URL:** `http://127.0.0.1:8000` (API prefix `/api/v1`; health probes at `/health` and `/health/live`)  
**Swagger UI:** `http://127.0.0.1:8000/docs`  
**OpenAPI Schema:** `http://127.0.0.1:8000/openapi.json`  
**Content-Type:** `application/json; charset=utf-8`  
**Authentication:** **None required on backend endpoints.** Frontend applications manage their own authentication UI/sessions independently and must NOT expect or send backend JWTs for `/api/v1/*` endpoints.  
**Data Backing:** Live Supabase PostgreSQL (`5,254` reconciled records across `10` dataset tables + `7` empty Phase 7B clinical governance tables)

---

## 0. Frontend Integration Quickstart (CORS & Environment Variables)

### 0.1 Frontend Environment Variables
Configure your frontend client (Vite / React / Next.js) using public API URL variables only (never place `DATABASE_URL` or `AI_API_KEY` in frontend env files):

- **Vite / React:** `VITE_API_BASE_URL=http://127.0.0.1:8000/api/v1`
- **Next.js:** `NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000/api/v1`
- **Health Check URL:** `http://127.0.0.1:8000/health`

### 0.2 Backend CORS Configuration
Set `CORS_ORIGINS` in `backend/.env` as a comma-separated list or JSON array matching your frontend origin(s):
```env
CORS_ORIGINS="http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173,http://127.0.0.1:5173"
```
- Allowed HTTP methods: `GET`, `POST`, `PUT`, `PATCH`, `DELETE`, `OPTIONS`
- `allow_credentials`: `false` (no cookies or `Authorization` headers needed)
- Exposed header: `X-Request-ID`

### 0.3 Complete Endpoint Directory

| HTTP Method | Full Path | Purpose |
| :---: | :--- | :--- |
| `GET` | `/health` | Application + PostgreSQL readiness check (`SELECT 1`) |
| `GET` | `/health/live` | Lightweight process liveness check |
| `GET` | `/api/v1/meta/summary` | Live PostgreSQL counts & coverage flags |
| `GET` | `/api/v1/sources` | List all verified provenance sources with child counts & `pricing_scope` |
| `GET` | `/api/v1/sources/{source_id}` | Source provenance detail |
| `GET` | `/api/v1/facilities` | Search & filter Madhya Pradesh hospitals |
| `GET` | `/api/v1/facilities/facets` | Dynamic filter facet lists from PostgreSQL |
| `GET` | `/api/v1/facilities/{hospital_id}` | Single facility detail (exposes empty links & null coordinates) |
| `GET` | `/api/v1/professionals` | Search ABDM healthcare professionals |
| `GET` | `/api/v1/professionals/{doctor_id}` | Single professional detail |
| `GET` | `/api/v1/services` | Search laboratory/radiology medical services |
| `GET` | `/api/v1/services/{service_id}` | Single medical service detail |
| `GET` | `/api/v1/diagnostic-prices` | Search diagnostic reference rates |
| `GET` | `/api/v1/diagnostic-prices/{diagnostic_id}` | Single diagnostic rate detail (`DIAG_0042` preserved `null`) |
| `GET` | `/api/v1/procedure-prices` | Search CGHS Bhopal reference rates (NABH & Non-NABH) |
| `GET` | `/api/v1/procedure-prices/{procedure_id}` | Single procedure rate detail |
| `GET` | `/api/v1/medicines` | Search PMBI generic medicines & MRPs |
| `GET` | `/api/v1/medicines/{drug_code}` | Single medicine detail |
| `GET` | `/api/v1/search/suggestions` | Autocomplete suggestions backed by live DB (`2..25` items) |
| `POST` | `/api/v1/cost-estimates` | Decimal itemized reference cost subtotals (separated frameworks & currencies) |
| `POST` | `/api/v1/comparisons/facilities` | Evidence-based comparison of 2–5 facilities (`ranking_applied: false`) |
| `POST` | `/api/v1/navigation/specialty-recommendations` | Fail-closed (`503 CLINICAL_ROUTING_NOT_CONFIGURED` until clinician-approved mappings exist) |
| `POST` | `/api/v1/assistant/chat` | Stateless, DB-grounded AI assistant (`503 AI_PROVIDER_NOT_CONFIGURED` until `AI_API_KEY` set) |

---

## 1. Global Conventions, Pagination, Search & Error Envelope

### 1.1 Advanced Search & Relevance Ranking (`q` Parameter)
All collection endpoints supporting `q` apply a unified 4-tier matching and ranking strategy:
1. **Exact Match** (highest score, case-insensitive)
2. **Prefix Match** (`q%`)
3. **Substring Match** (`%q%`, primary field weighted above secondary fields)
4. **Fuzzy Trigram Match** (PostgreSQL `pg_trgm`: `similarity >= 0.30` or `word_similarity >= 0.48`, enabled only when normalized `len(q) >= 3`)

- Empty or whitespace-only `q` values are normalized to `null` (no search filter applied).
- When `q` is non-empty and `sort_by` is omitted (or `sort_by=relevance`), results are ordered by relevance descending with deterministic tie-breaking. When an explicit `sort_by` column is passed, that column controls primary sort order.

### 1.2 Standard Pagination Envelope

All paginated `GET` collection endpoints accept:
- `page`: `integer >= 1` (default `1`)
- `page_size`: `integer` between `1` and `100` (default `20`)

```json
{
  "items": [],
  "pagination": {
    "page": 1,
    "page_size": 20,
    "total_items": 233,
    "total_pages": 12,
    "has_next": true,
    "has_prev": false
  },
  "meta": {
    "source_ids": ["SRC_HOSP_MP"],
    "notice": null
  }
}
```

### 1.2 Standard Error Response Envelope

```json
{
  "error": {
    "code": "RESOURCE_NOT_FOUND",
    "message": "Facility with id 'NON_EXISTENT_ID' was not found.",
    "details": null,
    "request_id": "req_d30a5102b256"
  }
}
```

| HTTP Status | `error.code` | Trigger |
| :---: | :--- | :--- |
| `400` | `BAD_REQUEST` | Invalid range filter (e.g., `price_min > price_max`, `registration_year_min > registration_year_max`) |
| `404` | `RESOURCE_NOT_FOUND` | Domain lookup by ID/code not found |
| `404` | `NOT_FOUND` | Unknown route path |
| `422` | `VALIDATION_ERROR` | Query parameter validation error (`page < 1`, `page_size > 100`, invalid `sort_by`, etc.) |
| `500` | `INTERNAL_SERVER_ERROR` | Sanitized unexpected server error |
| `503` | `DATABASE_UNAVAILABLE` | Sanitized database query/connectivity failure |

### 1.3 Mandatory Data Integrity Guarantees

1. **No False Doctor–Hospital Links:** `doctor_hospital_affiliations` contains `0` rows; facilities return `linked_professionals: []`, `affiliations_available: false`, and professionals return `hospital_affiliations: []`, `affiliations_available: false`.
2. **No Fabricated Accreditations:** `accreditations` contains `0` rows; facilities return `accreditations: []`, `accreditations_available: false`.
3. **Null Geolocation Guard:** All `233` facilities have `address: null`, `locality: null`, `pin_code: null`, `latitude: null`, `longitude: null`, and `has_coordinates: false`.
4. **Reference Rate Labeling:** CGHS procedures carry `"tariff_scope": "CGHS Bhopal Reference Rate — Not hospital-specific"`; diagnostic prices carry `"price_scope": "Reference Standard Rate — Not hospital-specific"`.
5. **Zero-MRP Guard:** All `353` PMBI products with `mrp == 0.0` carry `is_zero_mrp: true`, `mrp_status: "not_published_zero_mrp"`, and `"mrp_notice": "MRP not published in source; does not mean the medicine is free."`.
6. **Null Price Guard:** `DIAG_0042` (`VITAMIN D`) and `28` deleted/cross-referenced CGHS procedures preserve `null` numeric rates (never coerced to `0`).

---

## 2. Health & Metadata

### `GET /health`
Verifies FastAPI liveness and PostgreSQL connectivity (`SELECT 1`). Returns `200 OK` when connected or `503 Service Unavailable` when disconnected.

```json
{
  "status": "ok",
  "application": "Arogyaone API",
  "version": "0.1.0",
  "database": "connected"
}
```

### `GET /health/live`
Lightweight liveness probe without database queries (`200 OK`).

```json
{
  "status": "ok",
  "application": "Arogyaone API",
  "version": "0.1.0"
}
```

### `GET /api/v1/meta/summary`
Dynamic record counts and capability coverage derived from PostgreSQL (`200 OK`).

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

---

## 3. Facilities

### `GET /api/v1/facilities`
- **Filters:** `q` (hospital name), `district`, `state`, `hospital_type`, `empanelment_type`, `specialty_code` (repeatable, exact token match), `has_upgrades` (`bool`), `sort_by` (`hospital_name` | `district` | `source_serial_no`), `sort_order` (`asc` | `desc`), `page`, `page_size`.
- **Example Request:** `GET /api/v1/facilities?district=Bhopal&page_size=1`
- **Example Response (`200 OK`):**
```json
{
  "items": [
    {
      "hospital_id": "HOSP23G02075",
      "source_serial_no": 1,
      "hospital_name": "DISTRICT HOSPITAL AGAR MALWA",
      "hospital_type": "Public",
      "empanelment_type": "PMJAY",
      "hospital_contact": "7389464662",
      "application_status": "Hospital Approved for Empanelment",
      "current_specialities": ["M1", "M7", "M2", "M3", "S1", "S16", "S3", "S4", "S5"],
      "upgraded_specialities": [],
      "onboarded_convergence_scheme": false,
      "location": {
        "address": null,
        "locality": null,
        "district": "Agar Malwa",
        "state": "MADHYA PRADESH",
        "pin_code": null,
        "latitude": null,
        "longitude": null,
        "has_coordinates": false
      },
      "source_id": "SRC_HOSP_MP"
    }
  ],
  "pagination": {
    "page": 1,
    "page_size": 1,
    "total_items": 233,
    "total_pages": 233,
    "has_next": true,
    "has_prev": false
  },
  "meta": {
    "source_ids": ["SRC_HOSP_MP"],
    "notice": null
  }
}
```

### `GET /api/v1/facilities/facets`
Returns distinct `districts`, `states`, `hospital_types`, `empanelment_types`, and `specialty_codes` queried dynamically from PostgreSQL.

### `GET /api/v1/facilities/{hospital_id}`
Returns full facility detail including `specialities_selected`, `submitted_date`, `status_updated_date`, `accreditations: []`, `accreditations_available: false`, `linked_professionals: []`, `affiliations_available: false`, and embedded `source`.

---

## 4. Healthcare Professionals

### `GET /api/v1/professionals`
- **Filters:** `q` (`doctor_name` or `registration_number`), `category`, `registering_council`, `registration_year_min`, `registration_year_max`, `page`, `page_size`.
- **Example Request:** `GET /api/v1/professionals?category=Doctor%20(Allopathic)&page_size=1`
- **Example Response (`200 OK`):**
```json
{
  "items": [
    {
      "doctor_id": "71-3222-2301-5464",
      "hp_id": "71-3222-2301-5464",
      "registration_number": "MP-37608",
      "doctor_name": "Zoya Laiq Khan",
      "doctor_category": "Doctor (Allopathic)",
      "registering_council": "Madhya Pradesh Medical Council (Bhopal Medical Council/ Mahakaushal Medical Council)",
      "registration_year": 2024,
      "source_note": null,
      "hospital_affiliations": [],
      "affiliations_available": false,
      "source_id": "SRC_DOC_ABDM"
    }
  ],
  "pagination": {
    "page": 1,
    "page_size": 1,
    "total_items": 41,
    "total_pages": 41,
    "has_next": true,
    "has_prev": false
  },
  "meta": {
    "source_ids": ["SRC_DOC_ABDM"],
    "notice": "Hospital affiliation data is not present in the current dataset; professionals are not linked to hospitals."
  }
}
```

### `GET /api/v1/professionals/{doctor_id}`
Returns single ABDM professional record with embedded `source` and `hospital_affiliations: []`.

---

## 5. Medical Services & Diagnostic Prices

### `GET /api/v1/services` & `GET /api/v1/services/{service_id}`
- **Filters:** `q` (`service_name` or `patient_guide`), `service_type` (`Laboratory` | `Radiology`), `category`, `page`, `page_size`.
- Joins `diagnostic_prices` 1:1 into `diagnostic_price`.

### `GET /api/v1/diagnostic-prices` & `GET /api/v1/diagnostic-prices/{diagnostic_id}`
- **Filters:** `q` (`service_name`), `service_type`, `category`, `price_min`, `price_max`, `exclude_missing_price` (`bool`, default `false`), `sort_by` (`diagnostic_id` | `price` | `service_name`), `sort_order` (`asc` | `desc`), `page`, `page_size`.
- **Example (`GET /api/v1/diagnostic-prices/DIAG_0042`):**
```json
{
  "diagnostic_id": "DIAG_0042",
  "service_id": "SVC_DIAG_0042",
  "service_name": "VITAMIN D",
  "service_type": "Laboratory",
  "category": "Vitamins",
  "patient_guide": "Vitamin level assessment.",
  "price": null,
  "currency": "INR",
  "price_type": "reference_standard_rate",
  "price_scope": "Reference Standard Rate — Not hospital-specific",
  "is_price_missing": true,
  "price_status": "not_listed",
  "remarks": "Charge not listed in source data",
  "effective_date": null,
  "source_id": "SRC_DIAG_LIST",
  "source": {
    "source_id": "SRC_DIAG_LIST",
    "source_name": "User-supplied Laboratory & Radiology Standard Price List",
    "original_url": null,
    "collection_date": null,
    "effective_date": null,
    "source_type": "reference_tariff"
  }
}
```

---

## 6. Procedure Prices (CGHS Bhopal Reference Tariffs)

### `GET /api/v1/procedure-prices` & `GET /api/v1/procedure-prices/{procedure_id}`
- **Filters:** `q` (`procedure_name`), `section`, `include_deleted` (`bool`, default `false`), `non_nabh_max`, `nabh_max`, `sort_by` (`cghs_sr_no` | `non_nabh_rate` | `nabh_rate` | `procedure_name`), `sort_order` (`asc` | `desc`), `page`, `page_size`.
- **Example (`GET /api/v1/procedure-prices/CGHS_0384`):**
```json
{
  "procedure_id": "CGHS_0384",
  "cghs_sr_no": 384,
  "procedure_name": "Muscle Biopsy (See CGHS rate code 1724)",
  "section": "Biopsies",
  "non_nabh_rate": null,
  "nabh_rate": null,
  "currency": "INR",
  "remarks": "See code 1724",
  "is_deleted_or_cross_ref": true,
  "reference_classification": "cghs_reference_rate",
  "tariff_scope": "CGHS Bhopal Reference Rate — Not hospital-specific",
  "source_id": "SRC_CGHS_BPL",
  "source": {
    "source_id": "SRC_CGHS_BPL",
    "source_name": "CGHS Package Rate List, Bhopal (1,856 procedures/investigations PDF)",
    "original_url": null,
    "collection_date": null,
    "effective_date": "2024-02-01",
    "source_type": "reference_tariff"
  }
}
```

---

## 7. Medicines (PMBI Reference MRP)

### `GET /api/v1/medicines` & `GET /api/v1/medicines/{drug_code}`
- **Filters:** `q` (`generic_name`), `exclude_zero_mrp` (`bool`, default `false`), `mrp_min`, `mrp_max`, `sort_by` (`source_sr_no` | `mrp` | `generic_name` | `drug_code`), `sort_order` (`asc` | `desc`), `page`, `page_size`.
- **Example (`GET /api/v1/medicines/701`):**
```json
{
  "drug_code": 701,
  "source_sr_no": 512,
  "generic_name": "Pilocarpine Eye Drops IP 2% W/V",
  "unit_size": "10 ml Vial",
  "mrp": 0.0,
  "currency": "INR",
  "is_zero_mrp": true,
  "mrp_status": "not_published_zero_mrp",
  "mrp_notice": "MRP not published in source; does not mean the medicine is free.",
  "price_classification": "pmbi_reference_mrp",
  "source_id": "SRC_PMBI_MRP",
  "source": {
    "source_id": "SRC_PMBI_MRP",
    "source_name": "PMBI Product List PDF (195 pages, 2,453 products, Sr. No. 1-2453)",
    "original_url": null,
    "collection_date": null,
    "effective_date": null,
    "source_type": "product_mrp_list"
  }
}
```

---

## 8. Sources (Provenance Registry)

### `GET /api/v1/sources` & `GET /api/v1/sources/{source_id}`
Returns provenance records (optionally filtered via `q` on `GET /api/v1/sources`) with live `record_count` and per-table `table_counts` calculated via a single SQL `UNION ALL` query.

```json
{
  "items": [
    {
      "source_id": "SRC_CGHS_BPL",
      "source_name": "CGHS Package Rate List, Bhopal (1,856 procedures/investigations PDF)",
      "original_url": null,
      "collection_date": null,
      "effective_date": "2024-02-01",
      "source_type": "reference_tariff",
      "record_count": 1856,
      "table_counts": { "procedure_prices": 1856 }
    }
  ],
  "total_sources": 5
}
```

---

## 9. Search Suggestions

### `GET /api/v1/search/suggestions`
Returns deduplicated, relevance-ranked autocomplete suggestions backed strictly by PostgreSQL records.

**Query Parameters:**
- `q` (`string`, max `100`): Search prefix or term (returns `items: []` when `< 2` non-whitespace characters).
- `entity_type` (`list[facility | professional | service | procedure | medicine]`, optional, repeatable): Restrict suggestions to specific entity types.
- `limit` (`integer`, default `10`, `1 <= limit <= 25`): Maximum suggestions returned.

**Example Request:** `GET /api/v1/search/suggestions?q=paracetaml&limit=2`

**Example Response (`200 OK`):**
```json
{
  "query": "paracetaml",
  "items": [
    {
      "entity_type": "medicine",
      "entity_id": "1",
      "label": "Aceclofenac 100mg and Paracetamol 325mg Tablets",
      "subtitle": "10's",
      "source_id": "SRC_PMBI_MRP",
      "match_type": "fuzzy"
    },
    {
      "entity_type": "medicine",
      "entity_id": "637",
      "label": "Aceclofenac 100mg, Paracetamol 325mg and Chlorzoxazone 250mg Tablets",
      "subtitle": "10's",
      "source_id": "SRC_PMBI_MRP",
      "match_type": "fuzzy"
    }
  ],
  "total": 2
}
```

---

## 10. Cost Estimation (Reference-Based)

### `POST /api/v1/cost-estimates`
Computes itemized **reference-tariff subtotals** from PostgreSQL using Python `Decimal` (`ROUND_HALF_UP` to 2 decimal places). Never trusts client prices/totals (`extra="forbid"`), keeps pricing frameworks separated, excludes `DIAG_0042` / deleted CGHS rows / `is_zero_mrp=true` items from totals, and always returns `patient_payable_total: null`.

**Request Body:**
```json
{
  "items": [
    { "item_type": "diagnostic", "item_id": "DIAG_0001", "quantity": 2 },
    { "item_type": "diagnostic", "item_id": "DIAG_0042", "quantity": 1 },
    { "item_type": "procedure", "item_id": "CGHS_0003", "quantity": 1, "procedure_rate_basis": "both" },
    { "item_type": "medicine", "item_id": 1, "quantity": 3 },
    { "item_type": "medicine", "item_id": 701, "quantity": 1 }
  ]
}
```

- **Validation Rules:** `1 <= len(items) <= 50`; `quantity > 0` and `<= 1000`; `procedure_rate_basis` (`nabh` | `non_nabh` | `both`) valid only for `procedure` items; `medicine.item_id` must be a positive integer `drug_code`; unknown IDs return `404 RESOURCE_NOT_FOUND` with `details.missing_items`.

**Response (`200 OK`, verified against live Supabase records `DIAG_0001`, `CGHS_0001`, `701`):**
```json
{
  "estimate_id": "est_...",
  "currency": "INR",
  "currency_status": "single_currency",
  "rounding_policy": "ROUND_HALF_UP (2 decimal places)",
  "requested_items_count": 3,
  "items": [],
  "subtotals": {
    "diagnostics_reference_total": 50.0,
    "diagnostics_reference_totals_by_currency": { "INR": 50.0 },
    "diagnostics_calculable_count": 1,
    "diagnostics_unavailable_count": 0,
    "procedures_non_nabh_reference_total": 350.0,
    "procedures_non_nabh_reference_totals_by_currency": { "INR": 350.0 },
    "procedures_non_nabh_calculable_count": 1,
    "procedures_nabh_reference_total": 350.0,
    "procedures_nabh_reference_totals_by_currency": { "INR": 350.0 },
    "procedures_nabh_calculable_count": 1,
    "procedures_unavailable_count": 0,
    "medicines_mrp_reference_total": null,
    "medicines_mrp_reference_totals_by_currency": null,
    "medicines_calculable_count": 0,
    "medicines_unavailable_count": 1
  },
  "patient_payable_total": null,
  "patient_payable_unavailable_reason": "Hospital-specific billing rates, clinical treatment plans, and patient eligibility are unavailable; separate reference-tariff subtotals cannot be combined into a patient-payable total.",
  "sources": [],
  "warnings": [
    "NABH reference rate does not establish that any facility is NABH accredited.",
    "Medicine drug_code=701 (Pilocarpine Eye Drops IP 2% W/V, 10 ml Vial) has MRP=0.00 in source; MRP is not published and does not mean the medicine is free."
  ],
  "disclaimer": "Reference estimate computed strictly from database-stored source tariffs and MRPs. Separate pricing sources and currencies are never combined into a patient-payable bill, and this output is not a hospital quotation, clinical recommendation, or insurance approval."
}
```

---

## 11. Facility Comparison (Evidence-Based)

### `POST /api/v1/comparisons/facilities`
Compares **2 to 5** unique valid `hospital_id` values strictly on verified PostgreSQL attributes without price or quality rankings (`ranking_applied: false`).

**Request Body:**
```json
{
  "hospital_ids": ["HOSP23G100126", "HOSP23G01396"]
}
```

- **Validation & Errors:** `2 <= len(hospital_ids) <= 5` (`422`); duplicate IDs return `400 BAD_REQUEST`; missing IDs return `404 RESOURCE_NOT_FOUND` with `details.missing_hospital_ids`.
- **Response Fields:** `facilities` (preserves requested order, NULL coordinates, `accreditations_available: false`, `affiliations_available: false`), `comparison_matrix` (`shared_specialty_codes`, `unique_specialty_codes_by_hospital`, `same_district`, `ranking_applied: false`), `unavailable_comparison_fields` (explicitly listing hospital-specific prices, verified facility services, doctor affiliations, accreditations, address/coordinates, and distance/proximity), `data_coverage_notices`, and `sources`.

---

## 12. Clinical Navigation Infrastructure (`POST /api/v1/navigation/specialty-recommendations`)

Checks PostgreSQL for verified, clinician-reviewed, `approved_for_production` symptom-to-specialty mappings (`symptom_specialty_mappings` joined with `symptom_concepts`, `canonical_specialties`, `clinical_sources`, and `clinical_review_audit_log`).

**Request Body (`SpecialtyRecommendationRequest`):**
```json
{
  "symptoms": ["Persistent fever"],
  "language": "en",
  "population_context": "adult"
}
```
- **Validation Rules:** `1 <= len(symptoms) <= 10`; each symptom string `2..200` non-whitespace characters (`extra="forbid"`); `population_context` in `adult | pediatric | maternal | elderly | unspecified`.

**Current Availability Status (`503 Service Unavailable`):**
Until verified clinical sources, reuse permissions, and qualified clinical reviews populate `approved_for_production` mappings in PostgreSQL, requests fail closed with zero clinical recommendations, disabled emergency classification, and unavailable facility matching:
```json
{
  "error": {
    "code": "CLINICAL_ROUTING_NOT_CONFIGURED",
    "message": "Clinical specialty navigation is currently unavailable because no production-approved symptom-to-specialty mappings exist in PostgreSQL.",
    "details": {
      "routing_status": "unavailable",
      "emergency_engine_status": "disabled",
      "facility_matching_status": "unavailable",
      "recommendations": []
    },
    "request_id": "req_..."
  }
}
```

---

## 13. Grounded AI Assistant (`POST /api/v1/assistant/chat`)

Stateless, database-grounded assistant requiring **no backend JWT or login flow**. Orchestrates one turn over 9 allow-listed read-only backend retrieval tools (`search_facilities`, `search_professionals`, `search_services`, `search_diagnostic_prices`, `search_procedure_prices`, `search_medicines`, `estimate_reference_cost`, `compare_facilities`, `get_source_information`) via the configured Google Gemini provider adapter.

**Request Body (`AssistantChatRequest`, `extra="forbid"`):**
```json
{
  "message": "What is the CGHS rate for Consultation OPD in Bhopal?",
  "language": "en"
}
```

**Response (`200 OK` when `AI_API_KEY` is configured and `ASSISTANT_ENABLED=true`):**
```json
{
  "request_status": "answered",
  "assistant_message": "...",
  "referenced_records": [
    {
      "entity_type": "procedure_price",
      "entity_id": "CGHS_0001",
      "label": "Consultation OPD [General]",
      "source_id": "SRC_CGHS_BPL",
      "source_name": "CGHS Package Rate List, Bhopal (1,856 procedures/investigations PDF)",
      "pricing_scope": "CGHS Bhopal Reference Rate — Not hospital-specific",
      "notes": []
    }
  ],
  "sources": [],
  "pricing_scopes": ["CGHS Bhopal Reference Rate — Not hospital-specific"],
  "unavailable_data_notices": [],
  "tool_operations": [
    {
      "tool_name": "search_procedure_prices",
      "arguments": { "q": "Consultation OPD", "include_deleted": false, "limit": 5 },
      "result_count": 1,
      "status": "ok"
    }
  ],
  "provider_metadata": {
    "primary_model": "gemini-helium",
    "model_used": "gemini-helium",
    "fallback_model": "gemini-3.5-flash-lite",
    "fallback_used": false,
    "fallback_reason": null,
    "provider_status": "ok",
    "provider_attempts": 2
  },
  "disclaimer": "Arogyaone Assistant provides factual information strictly from verified public datasets..."
}
```

**Model Fallback & Error Codes (`POST /api/v1/assistant/chat`):**
- **Automatic Request-Level Quota Fallback:** Primary requests target `AI_MODEL` (`gemini-helium`). When Google returns HTTP `429 RESOURCE_EXHAUSTED` with confirmed model-specific quota exhaustion (`QuotaFailure.violations` scoped to the primary model), the backend retries that unresolved step **at most once per request** against `AI_FALLBACK_MODEL` (`gemini-3.5-flash-lite`) using the same `AI_API_KEY` and preserving completed tool-call history without re-running already-completed DB retrievals. Project-wide/billing 429s, `400`, `401`, `403`, `404`, `503`, timeouts, and malformed responses never trigger fallback.
- `503 AI_PROVIDER_NOT_CONFIGURED`: Returned whenever `AI_API_KEY` is unset or `ASSISTANT_ENABLED=false` (never simulates AI output).
- `503 AI_PROVIDER_UNAVAILABLE`: Returned when the provider is unavailable (`503`), or when both primary and fallback models fail during an eligible fallback attempt (includes safe `details.fallback_attempted`, `details.fallback_model`, and `details.fallback_reason` without raw upstream payloads or secrets).
- `422 VALIDATION_ERROR`: Message blank, `< 2` chars, `> AI_MAX_INPUT_CHARS`, or unsupported fields (such as `conversation_id`).
- `429 AI_PROVIDER_RATE_LIMITED` / `502 AI_PROVIDER_ERROR` / `504 AI_PROVIDER_TIMEOUT`: Non-eligible rate limits, upstream failures, or timeouts returned safely without fabricated fallback text.
- `200 OK` with `request_status: "clinical_boundary_refusal"`: Returned when asked for medical diagnosis, prescriptions, dosages, emergency classification, or unverified symptom-to-specialty routing.
- Does not store conversation transcripts or raw symptom descriptions by default.
