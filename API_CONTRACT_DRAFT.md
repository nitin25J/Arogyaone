# AROGYAONE — REST API CONTRACT DRAFT (v1)

**Version:** `v1.0-draft` (Updated post-Phase 4; finalized Phase 4 core read contract at `documentation/API_CONTRACT_V1.md`)  
**Base URL:** `/api/v1` (Health probes at `/health` and `/health/live`)  
**Content-Type:** `application/json; charset=utf-8`  
**Reference Dataset:** `Arogyaone_Final_Dataset.zip` (5,254 records across 10 CSV tables)

---

## 1. Global Conventions, Pagination & Error Format

### 1.1 Standard Pagination Envelope (List Endpoints)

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
    "source_ids": ["SRC_HOSP_MP"]
  }
}
```

### 1.2 Standard Error Response Schema

Every `4xx` / `5xx` error returns a consistent JSON payload:

```json
{
  "error": {
    "code": "RESOURCE_NOT_FOUND",
    "message": "Hospital with id 'HOSP_INVALID' was not found.",
    "details": null,
    "request_id": "req_9f83a1c2"
  }
}
```

| HTTP Status | `error.code` | Trigger Condition |
| :---: | :--- | :--- |
| `400` | `BAD_REQUEST` | Invalid domain state (e.g., duplicate IDs in comparison, empty estimator payload) |
| `401` | `UNAUTHORIZED` | Missing, expired, or invalid Supabase JWT on `/api/v1/me/*` routes |
| `404` | `RESOURCE_NOT_FOUND` | Requested primary key (`hospital_id`, `doctor_id`, `drug_code`, etc.) does not exist |
| `422` | `VALIDATION_ERROR` | Pydantic field/query validation failure (`details` includes field-level errors) |
| `429` | `RATE_LIMIT_EXCEEDED` | Rate limit hit (primarily `/api/v1/assistant/query`) |
| `500` | `INTERNAL_SERVER_ERROR` | Unhandled server error |
| `503` | `SERVICE_UNAVAILABLE` | Database unreachable or external LLM provider timeout |

### 1.3 Data Integrity Guarantees Across All Responses

1. **No False Doctor–Hospital Links:** `doctor_hospital_affiliations` is currently empty (`0` rows). Facility endpoints return `linked_professionals_count: 0` and `affiliations_available: false`; professional endpoints return `hospital_affiliations: []`.
2. **Reference Rate Labeling:** CGHS procedure rates (`procedure_prices`) include `reference_classification: "cghs_reference_rate"` and `tariff_scope: "CGHS Bhopal Reference Rate"`. PMBI medicines include `price_classification: "pmbi_reference_mrp"`.
3. **Zero-MRP Guard:** Medicines with `mrp == 0.0` always return `is_zero_mrp: true` and `mrp_status: "not_published_zero_mrp"` so frontends never display `"Free"` or `"₹0"`.
4. **Null Price Guard:** Missing diagnostic prices (`DIAG_0042`) and deleted/cross-referenced CGHS procedures (`28` rows) return `null` for numeric rates — never `0`.
5. **Null Geolocation Guard:** All `233` facilities currently have `address: null`, `locality: null`, `pin_code: null`, `latitude: null`, `longitude: null`, and `has_coordinates: false`.

---

## 2. Health & Metadata Endpoints

### `GET /health`
Verifies FastAPI liveness and PostgreSQL connectivity (`SELECT 1`).

**Response `200 OK`:**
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

### `GET /api/v1/meta/summary`
Returns live dataset coverage, record counts, and known capability flags for frontend initialization (filter dropdowns & capability banners).

**Response `200 OK`:**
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

## 3. Facilities (Hospitals)

### `GET /api/v1/facilities`
Discover empaneled hospitals in Madhya Pradesh.

**Query Parameters:**
| Param | Type | Validation / Allowed Values | Description |
| :--- | :--- | :--- | :--- |
| `q` | `string` | max length `100` | Case-insensitive fuzzy search on `hospital_name` |
| `district` | `string` | e.g., `Bhopal`, `Indore`, `Agar Malwa` | Exact/case-insensitive district filter (22 MP districts) |
| `state` | `string` | default none | Exact state filter (`MADHYA PRADESH`) |
| `hospital_type` | `string` | `Public`, `Private(For Profit)`, `Private(Not For Profit)` | Facility ownership type |
| `empanelment_type` | `string` | `PMJAY`, `Only CGHS` | Empanelment scheme |
| `specialty_code` | `string[]` | repeatable param (`?specialty_code=M1&specialty_code=S4`) | Matches hospitals containing all specified codes in `current_specialty_codes` |
| `has_upgrades` | `boolean` | `true` / `false` | Filter hospitals with non-null `upgraded_specialities` (60 hospitals) |
| `sort_by` | `string` | `hospital_name` (default), `district`, `source_serial_no` | Sort field |
| `sort_order` | `string` | `asc` (default), `desc` | Sort direction |
| `page`, `page_size` | `integer` | `page >= 1`, `1 <= page_size <= 100` | Pagination |

**Response `200 OK`:**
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
    "page_size": 20,
    "total_items": 233,
    "total_pages": 12,
    "has_next": true,
    "has_prev": false
  },
  "meta": {
    "source_ids": ["SRC_HOSP_MP"]
  }
}
```

### `GET /api/v1/facilities/facets`
Returns distinct `districts`, `hospital_types`, `empanelment_types`, and `specialty_codes` for UI filter dropdowns.

### `GET /api/v1/facilities/{hospital_id}`
Full detail for a single hospital, including provenance metadata and empty-state notices for affiliations and accreditations.

**Response `200 OK`:**
```json
{
  "hospital_id": "HOSP23G115186",
  "source_serial_no": 3,
  "hospital_name": "CHC NALKHEDA",
  "hospital_type": "Public",
  "empanelment_type": "PMJAY",
  "hospital_contact": "9425938733",
  "application_status": "Hospital Approved for Empanelment",
  "specialities_selected": ["M1", "M7"],
  "current_specialities": ["M1", "M7", "ER", "ID", "MP", "NA", "SG", "SO"],
  "upgraded_specialities": ["ER", "ID", "MP", "NA", "SG", "SO"],
  "onboarded_convergence_scheme": false,
  "submitted_date": null,
  "status_updated_date": null,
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
  "accreditations": [],
  "accreditations_available": false,
  "linked_professionals": [],
  "affiliations_available": false,
  "source": {
    "source_id": "SRC_HOSP_MP",
    "source_name": "Hospitals_and_healthcare_facilities.zip (19 + 3 MP district exports)",
    "source_type": "government_registry",
    "collection_date": "2026-12-20",
    "effective_date": null
  }
}
```

---

## 4. Healthcare Professionals

### `GET /api/v1/professionals`
Search ABDM-registered healthcare professionals across 6 categories.

**Query Parameters:**
| Param | Type | Validation / Allowed Values | Description |
| :--- | :--- | :--- | :--- |
| `q` | `string` | max length `100` | Search by `doctor_name` or `registration_number` |
| `category` | `string` | `Doctor (Allopathic)`, `Nurse`, `AYUSH - Ayurvedic/Unani`, `Pharmacist`, `AYUSH - Homoeopathy`, `Dentist` | Professional category |
| `registering_council` | `string` | max length `120` | Substring or exact council filter |
| `registration_year_min` | `integer` | `1940 <= x <= 2030` | Minimum registration year |
| `registration_year_max` | `integer` | `1940 <= x <= 2030` | Maximum registration year |
| `page`, `page_size` | `integer` | `page >= 1`, `1 <= page_size <= 100` | Pagination |

**Response `200 OK`:**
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
    "page_size": 20,
    "total_items": 156,
    "total_pages": 8,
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
Retrieve a single professional record by ABDM `doctor_id` (with `source` object and `hospital_affiliations: []`).

---

## 5. Medical Services & Diagnostic Prices

### `GET /api/v1/services`
Browse the 159 Laboratory and Radiology services with embedded reference price metadata.

**Query Parameters:**
| Param | Type | Validation / Allowed Values | Description |
| :--- | :--- | :--- | :--- |
| `q` | `string` | max length `100` | Search `service_name` or `patient_guide` |
| `service_type` | `string` | `Laboratory`, `Radiology` | Service modality |
| `category` | `string` | e.g., `CT Plain`, `Hematology`, `Glucose & Diabetes` | Filter by one of 21 categories |
| `page`, `page_size` | `integer` | `page >= 1`, `1 <= page_size <= 100` | Pagination |

### `GET /api/v1/services/{service_id}`
Detail for a single medical service (`SVC_DIAG_0001`) including its 1:1 `diagnostic_price` and `source`.

### `GET /api/v1/diagnostic-prices`
Query diagnostic reference prices joined with `medical_services`.

**Query Parameters:**
| Param | Type | Validation / Allowed Values | Description |
| :--- | :--- | :--- | :--- |
| `q` | `string` | max length `100` | Search `service_name` |
| `service_type` | `string` | `Laboratory`, `Radiology` | Service type |
| `category` | `string` | — | Service category |
| `price_min`, `price_max` | `number` | `>= 0` | Price range in INR |
| `exclude_missing_price` | `boolean` | default `false` | If `true`, hides rows where `is_price_missing=true` (`DIAG_0042`) |
| `sort_by` | `string` | `diagnostic_id` (default), `price`, `service_name` | Sort field (`price` sorts `NULLS LAST`) |
| `sort_order` | `string` | `asc` (default), `desc` | Sort direction |

**Response `200 OK` (showing normal + missing-price item):**
```json
{
  "items": [
    {
      "diagnostic_id": "DIAG_0001",
      "service_id": "SVC_DIAG_0001",
      "service_name": "BLOOD SUGAR FBS,PPBS,RBS",
      "service_type": "Laboratory",
      "category": "Glucose & Diabetes",
      "patient_guide": "Glucose control and diabetes-related biochemical testing.",
      "price": 50.0,
      "currency": "INR",
      "price_type": "reference_standard_rate",
      "is_price_missing": false,
      "price_status": "available",
      "remarks": "Per test (each)",
      "effective_date": null,
      "source_id": "SRC_DIAG_LIST"
    },
    {
      "diagnostic_id": "DIAG_0042",
      "service_id": "SVC_DIAG_0042",
      "service_name": "...",
      "service_type": "Laboratory",
      "category": "...",
      "patient_guide": "...",
      "price": null,
      "currency": "INR",
      "price_type": "reference_standard_rate",
      "is_price_missing": true,
      "price_status": "not_listed",
      "remarks": "Charge not listed in source data",
      "effective_date": null,
      "source_id": "SRC_DIAG_LIST"
    }
  ],
  "pagination": {
    "page": 1,
    "page_size": 20,
    "total_items": 159,
    "total_pages": 8,
    "has_next": true,
    "has_prev": false
  },
  "meta": {
    "source_ids": ["SRC_DIAG_LIST"]
  }
}
```

### `GET /api/v1/diagnostic-prices/{diagnostic_id}`
Retrieve a single diagnostic reference price by `diagnostic_id`.

---

## 6. Procedure Prices (CGHS Bhopal Reference Tariffs)

### `GET /api/v1/procedure-prices`
Search 1,856 CGHS Bhopal procedures and reference rates.

**Query Parameters:**
| Param | Type | Validation / Allowed Values | Description |
| :--- | :--- | :--- | :--- |
| `q` | `string` | max length `100` | Fuzzy search on `procedure_name` |
| `section` | `string` | max length `160` | Exact/substring filter across 64 CGHS sections |
| `include_deleted` | `boolean` | default `false` | When `false`, excludes the 28 `is_deleted_or_cross_ref=true` rows |
| `non_nabh_max` | `number` | `>= 0` | Max Non-NABH CGHS reference rate (INR) |
| `nabh_max` | `number` | `>= 0` | Max NABH CGHS reference rate (INR) |
| `sort_by` | `string` | `cghs_sr_no` (default), `non_nabh_rate`, `nabh_rate`, `procedure_name` | Sort field |
| `sort_order` | `string` | `asc` (default), `desc` | Sort direction |

**Response `200 OK`:**
```json
{
  "items": [
    {
      "procedure_id": "CGHS_0003",
      "cghs_sr_no": 3,
      "procedure_name": "Dressings of wounds",
      "section": "General",
      "non_nabh_rate": 255.0,
      "nabh_rate": 300.0,
      "currency": "INR",
      "remarks": "w.e.f. 1.02.2024",
      "is_deleted_or_cross_ref": false,
      "reference_classification": "cghs_reference_rate",
      "tariff_scope": "CGHS Bhopal Reference Rate (Not hospital-specific)",
      "source_id": "SRC_CGHS_BPL"
    }
  ],
  "pagination": {
    "page": 1,
    "page_size": 20,
    "total_items": 1828,
    "total_pages": 92,
    "has_next": true,
    "has_prev": false
  },
  "meta": {
    "source_ids": ["SRC_CGHS_BPL"]
  }
}
```

### `GET /api/v1/procedure-prices/{procedure_id}`
Retrieve a single CGHS procedure record (`CGHS_0001`–`CGHS_1856`) with provenance.

---

## 7. Medicines (PMBI Reference MRP)

### `GET /api/v1/medicines`
Search 2,453 PMBI generic medicines.

**Query Parameters:**
| Param | Type | Validation / Allowed Values | Description |
| :--- | :--- | :--- | :--- |
| `q` | `string` | max length `100` | Fuzzy search on `generic_name` |
| `exclude_zero_mrp` | `boolean` | default `false` | If `true`, excludes the 353 rows with `is_zero_mrp=true` |
| `mrp_min`, `mrp_max` | `number` | `>= 0` | Filter by MRP (INR); only applies to priced items if `exclude_zero_mrp=true` |
| `sort_by` | `string` | `source_sr_no` (default), `mrp`, `generic_name` | Sort field |
| `sort_order` | `string` | `asc` (default), `desc` | Sort direction |

**Response `200 OK` (showing normal + zero-MRP warning):**
```json
{
  "items": [
    {
      "drug_code": 1,
      "source_sr_no": 1,
      "generic_name": "Aceclofenac 100mg and Paracetamol 325mg Tablets",
      "unit_size": "10's",
      "mrp": 10.32,
      "currency": "INR",
      "is_zero_mrp": false,
      "mrp_status": "available",
      "price_classification": "pmbi_reference_mrp",
      "source_id": "SRC_PMBI_MRP"
    },
    {
      "drug_code": 701,
      "source_sr_no": 512,
      "generic_name": "Pilocarpine Eye Drops IP 2% W/V",
      "unit_size": "10 ml Vial",
      "mrp": 0.0,
      "currency": "INR",
      "is_zero_mrp": true,
      "mrp_status": "not_published_zero_mrp",
      "mrp_notice": "MRP listed as 0 in source PMBI PDF; does not indicate a free medicine.",
      "price_classification": "pmbi_reference_mrp",
      "source_id": "SRC_PMBI_MRP"
    }
  ],
  "pagination": {
    "page": 1,
    "page_size": 20,
    "total_items": 2453,
    "total_pages": 123,
    "has_next": true,
    "has_prev": false
  },
  "meta": {
    "source_ids": ["SRC_PMBI_MRP"]
  }
}
```

### `GET /api/v1/medicines/{drug_code}`
Retrieve a single PMBI medicine record by integer `drug_code`.

---

## 8. Sources (Provenance Transparency)

### `GET /api/v1/sources`
Lists all 5 dataset provenance entries (`sources.csv`) with live record counts per source.

### `GET /api/v1/sources/{source_id}`
Retrieve a single source (`SRC_HOSP_MP`, `SRC_DOC_ABDM`, `SRC_DIAG_LIST`, `SRC_CGHS_BPL`, `SRC_PMBI_MRP`).

---

## 9. Healthcare Cost Estimation

### `POST /api/v1/cost-estimates`
Computes an itemized **reference cost estimate** across CGHS procedures, reference diagnostics, and PMBI medicines.

**Request Body:**
```json
{
  "rate_tier": "non_nabh",
  "procedures": [
    { "procedure_id": "CGHS_0001", "quantity": 1 },
    { "procedure_id": "CGHS_0384", "quantity": 1 }
  ],
  "diagnostics": [
    { "diagnostic_id": "DIAG_0001", "quantity": 2 },
    { "diagnostic_id": "DIAG_0042", "quantity": 1 }
  ],
  "medicines": [
    { "drug_code": 1, "quantity": 3 },
    { "drug_code": 701, "quantity": 1 }
  ]
}
```

**Validation Rules:**
- `rate_tier`: `"non_nabh"` | `"nabh"` (default `"non_nabh"`).
- At least 1 item across `procedures`, `diagnostics`, or `medicines`; max `50` total line items per request.
- `quantity`: integer `1 <= quantity <= 100`.
- Unknown IDs return `404 RESOURCE_NOT_FOUND` with the missing IDs listed in `error.details`.

**Response `200 OK`:**
```json
{
  "currency": "INR",
  "rate_tier": "non_nabh",
  "priced_items": {
    "procedures": [
      {
        "procedure_id": "CGHS_0001",
        "procedure_name": "Consultation OPD",
        "unit_rate": 350.0,
        "quantity": 1,
        "line_total": 350.0,
        "reference_classification": "cghs_reference_rate"
      }
    ],
    "diagnostics": [
      {
        "diagnostic_id": "DIAG_0001",
        "service_name": "BLOOD SUGAR FBS,PPBS,RBS",
        "unit_rate": 50.0,
        "quantity": 2,
        "line_total": 100.0,
        "price_type": "reference_standard_rate"
      }
    ],
    "medicines": [
      {
        "drug_code": 1,
        "generic_name": "Aceclofenac 100mg and Paracetamol 325mg Tablets",
        "unit_size": "10's",
        "unit_mrp": 10.32,
        "quantity": 3,
        "line_total": 30.96,
        "price_classification": "pmbi_reference_mrp"
      }
    ]
  },
  "unpriced_items": [
    {
      "item_type": "procedure",
      "item_id": "CGHS_0384",
      "label": "Muscle Biopsy (See CGHS rate code 1724)",
      "reason": "deleted_or_cross_referenced_cghs_item"
    },
    {
      "item_type": "diagnostic",
      "item_id": "DIAG_0042",
      "label": "...",
      "reason": "charge_not_listed_in_source_data"
    },
    {
      "item_type": "medicine",
      "item_id": "701",
      "label": "Pilocarpine Eye Drops IP 2% W/V",
      "reason": "zero_mrp_not_published_not_free"
    }
  ],
  "summary": {
    "procedures_subtotal": 350.0,
    "diagnostics_subtotal": 100.0,
    "medicines_subtotal": 30.96,
    "estimated_reference_total": 480.96,
    "priced_count": 3,
    "unpriced_count": 3,
    "is_partial_estimate": true
  },
  "sources": ["SRC_CGHS_BPL", "SRC_DIAG_LIST", "SRC_PMBI_MRP"],
  "disclaimer": "Reference estimate only (CGHS Bhopal rates, standard diagnostic reference rates, and PMBI generic MRPs). Actual hospital billing may vary; unpriced/zero-MRP items are excluded from totals."
}
```

---

## 10. Provider Comparison

### `POST /api/v1/comparisons/facilities`
Side-by-side comparison of **2 to 5** hospitals.

**Request Body:**
```json
{
  "hospital_ids": ["HOSP23G02075", "HOSP23G09539"]
}
```

**Validation Rules:**
- `hospital_ids`: unique list of `2 <= len <= 5` valid `hospital_id` strings.
- Returns `400 BAD_REQUEST` on duplicates; `404` if any ID is missing.

**Response `200 OK`:**
```json
{
  "facilities": [
    {
      "hospital_id": "HOSP23G02075",
      "hospital_name": "DISTRICT HOSPITAL AGAR MALWA",
      "district": "Agar Malwa",
      "state": "MADHYA PRADESH",
      "hospital_type": "Public",
      "empanelment_type": "PMJAY",
      "hospital_contact": "7389464662",
      "current_specialities": ["M1", "M7", "M2", "M3", "S1", "S16", "S3", "S4", "S5"],
      "upgraded_specialities": [],
      "specialty_count": 9,
      "accreditations": [],
      "linked_professionals_count": 0
    },
    {
      "hospital_id": "HOSP23G09539",
      "hospital_name": "CHC SUSNER",
      "district": "Agar Malwa",
      "state": "MADHYA PRADESH",
      "hospital_type": "Public",
      "empanelment_type": "PMJAY",
      "hospital_contact": "9179312340",
      "current_specialities": ["M1", "M7", "M2", "S4", "S5", "S6"],
      "upgraded_specialities": [],
      "specialty_count": 6,
      "accreditations": [],
      "linked_professionals_count": 0
    }
  ],
  "comparison_matrix": {
    "shared_speciality_codes": ["M1", "M2", "M7", "S4", "S5"],
    "unique_by_hospital": {
      "HOSP23G02075": ["M3", "S1", "S3", "S16"],
      "HOSP23G09539": ["S6"]
    },
    "same_district": true
  },
  "missing_data_notices": [
    "Hospital-specific treatment prices are not available in the dataset; use /api/v1/cost-estimates for CGHS/PMBI reference rates.",
    "Accreditation and doctor-hospital affiliation records are currently empty (0 records).",
    "Street addresses and lat/lng coordinates are unavailable; comparison is limited to district level."
  ],
  "source_id": "SRC_HOSP_MP"
}
```

---

## 11. Symptom-Based Specialty Navigation (Non-Diagnostic)

### `POST /api/v1/navigation/symptoms`
Maps user-entered symptom descriptions/keywords to relevant service categories, CGHS sections, and matching hospitals in a chosen district **without issuing a medical diagnosis**.

**Request Body:**
```json
{
  "symptom_text": "persistent chest discomfort and shortness of breath",
  "district": "Bhopal",
  "limit_hospitals": 5
}
```

**Validation Rules:**
- `symptom_text`: `3 <= len <= 500`.
- `district`: optional string.
- `limit_hospitals`: `1 <= x <= 20` (default `5`).

**Response `200 OK`:**
```json
{
  "is_medical_diagnosis": false,
  "emergency_warning": "If you are experiencing acute chest pain, severe breathlessness, or fainting, seek immediate emergency medical care or call 108/112.",
  "matched_navigation": [
    {
      "care_domain": "Cardiology & Emergency Care",
      "suggested_service_categories": ["Cardiac / Special Chemistry", "CT Angiography"],
      "suggested_cghs_sections": [
        "TREATMENT PROCEDURE CARDIOVASCULAR AND CARDIAC SURGERY & INVESTIGATIONS"
      ],
      "matching_pmjay_specialty_codes": ["MC", "ER"]
    }
  ],
  "recommended_services": [
    {
      "service_id": "SVC_DIAG_...",
      "service_name": "...",
      "category": "Cardiac / Special Chemistry",
      "reference_price": 450.0
    }
  ],
  "matching_hospitals": [
    {
      "hospital_id": "...",
      "hospital_name": "...",
      "district": "Bhopal",
      "hospital_type": "Public",
      "matched_specialty_codes": ["ER"]
    }
  ],
  "disclaimer": "Navigation guidance only. Arogyaone does not provide medical diagnoses or clinical advice."
}
```

---

## 12. AI Healthcare Assistant

### `POST /api/v1/assistant/query`
Database-grounded conversational helper over Arogyaone's verified PostgreSQL data.

**Request Body:**
```json
{
  "query": "What is the CGHS reference rate for OPD consultation and which PMJAY hospitals are in Bhopal?",
  "district": "Bhopal",
  "rate_tier": "non_nabh"
}
```

**Validation Rules:**
- `query`: `3 <= len <= 1000`.
- Rate-limited (e.g., `20 requests/minute` per IP).

**Response `200 OK`:**
```json
{
  "answer": "According to the CGHS Bhopal reference rate list (effective 2024-02-01), 'Consultation OPD' (CGHS_0001) has a reference rate of ₹350.00 (both Non-NABH and NABH). In Bhopal district, there are 14 empaneled hospitals in the registry, including...",
  "citations": [
    {
      "entity_type": "procedure",
      "entity_id": "CGHS_0001",
      "label": "Consultation OPD",
      "source_id": "SRC_CGHS_BPL"
    }
  ],
  "guardrails_applied": {
    "medical_diagnosis_blocked": true,
    "unlinked_doctor_hospital_enforced": true,
    "zero_mrp_not_free_enforced": true
  },
  "disclaimer": "Informational summary based on reference datasets (MP PMJAY Hospitals, ABDM Professionals, CGHS Bhopal, PMBI MRP). Not a diagnosis or guaranteed hospital quote."
}
```

---

## 13. Optional Authenticated User Workspace (Supabase Auth)

Protected by `Authorization: Bearer <supabase_access_token>` (`401 UNAUTHORIZED` if missing/invalid).

- `GET /api/v1/me/saved-estimates` — List user's saved reference cost estimates.
- `POST /api/v1/me/saved-estimates` — Save a computed estimate snapshot (`title`, `estimate_payload`).
- `DELETE /api/v1/me/saved-estimates/{estimate_id}` — Delete user-owned saved estimate.
