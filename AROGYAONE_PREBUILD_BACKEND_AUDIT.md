# AROGYAONE — PRE-BUILD BACKEND AUDIT, DATASET ANALYSIS & SYSTEM DESIGN

**Audit Date:** 2026-12-20  
**Project Root:** `D:\PROGRAMING FILE\Arogyaone`  
**Dataset Archive:** `D:\PROGRAMING FILE\Arogyaone\Dataset\Arogyaone_Final_Dataset.zip` (122,074 bytes)  
**Scope:** Phase 0 Pre-Build Audit & Architecture Design (Read-Only Analysis; No Code or Database Changes Executed)

---

## Executive Summary & Readiness Verdict

| Dimension | Current State | Assessment |
| :--- | :--- | :--- |
| **Codebase & Infra** | Greenfield directory containing only `Dataset\Arogyaone_Final_Dataset.zip` | **0% implemented** — no duplicate backend exists; clean start |
| **Dataset Quality** | 10 CSVs totaling **5,090 data rows** across **5 provenance sources** | **Clean referential integrity** (0 orphan FKs, 0 duplicate PKs) with well-flagged missing/zero/empty tables |
| **Core Reference APIs** | Hospitals (233), Professionals (156), Services (159), Diagnostics (159), Procedures (1,856), Medicines (2,453) | **Unblocked** — ready for immediate PostgreSQL schema creation & ingestion |
| **Relational/Geo Gaps** | Empty `doctor_hospital_affiliations.csv` (0 rows), empty `accreditations.csv` (0 rows), 100% NULL coordinates/addresses in `facility_locations.csv` | **Partially blocked features** — doctor-hospital linking, NABH verification, and map/radius search must remain disabled until verified data arrives |
| **Overall Verdict** | **READY FOR PHASE 1 IMPLEMENTATION** | Modular FastAPI + Supabase PostgreSQL monolith can reach **90–95% backend readiness** safely without fabricating missing links or prices |

---

## Task 1 — Existing Project Audit

### 1.1 Workspace Inventory

A recursive inspection of `D:\PROGRAMING FILE\Arogyaone` confirms that the workspace currently contains **only** the dataset archive:

- `D:\PROGRAMING FILE\Arogyaone\Dataset\Arogyaone_Final_Dataset.zip` (122,074 bytes)

There are **no** other directories, hidden files (`.git`, `.env`), source files, or configuration manifests in the project root.

### 1.2 Component Audit

| Component | Inspection Result | Status |
| :--- | :--- | :--- |
| **Frontend Application** | No React/Next.js/Vite or HTML/JS files present | **Not implemented** |
| **Backend Application** | No Python/FastAPI/Flask/Node server files present (no duplicate backend risk) | **Not implemented** |
| **Source Files** | None in workspace | **Not implemented** |
| **Dependencies** | No `requirements.txt`, `pyproject.toml`, `Poetry.lock`, or `package.json` | **Not implemented** |
| **Database Configuration** | No SQLAlchemy models, Alembic migrations, or SQL schemas | **Not implemented** |
| **Supabase Integration** | No Supabase client config, RLS policies, or connection string in workspace | **Not implemented** |
| **API Endpoints** | No routers or OpenAPI specs | **Not implemented** |
| **Environment Files** | No `.env` or `.env.example` | **Not implemented** |
| **Authentication** | No JWT/OAuth/Supabase Auth middleware | **Not implemented** |
| **Deployment Configuration** | No `render.yaml`, `Dockerfile`, `Procfile`, or CI/CD workflows | **Not implemented** |
| **Documentation** | No `README.md`, architecture docs, or prior dataset audit reports in repo | **Not implemented** |

### 1.3 Target Feature Readiness Classification

| Feature | Current Code Status | Data Readiness | Classification |
| :--- | :--- | :--- | :--- |
| **Hospital Discovery** (district, type, empanelment, specialty code) | No code | 233 MP hospitals + 22 districts in `hospitals.csv` | **Not implemented** (Data ready) |
| **Healthcare Professional Search** (name, category, council, year) | No code | 156 ABDM records across 6 categories in `doctors.csv` | **Not implemented** (Data ready) |
| **Medical Service Discovery** (lab & radiology + patient guide) | No code | 159 services in `medical_services.csv` | **Not implemented** (Data ready) |
| **Diagnostic Reference Prices** | No code | 159 rows in `diagnostic_prices.csv` (1 NULL price flagged) | **Not implemented** (Data ready) |
| **Procedure Reference Prices** (CGHS Bhopal NABH/Non-NABH) | No code | 1,856 rows in `procedure_prices.csv` (28 deleted/cross-ref flagged) | **Not implemented** (Data ready) |
| **Medicine Reference Search** (PMBI Jan Aushadhi MRP) | No code | 2,453 rows in `medicine_prices.csv` (353 zero-MRP flagged) | **Not implemented** (Data ready) |
| **Healthcare Cost Estimation** (reference-rate calculator) | No code | Can aggregate CGHS + Diagnostic + PMBI reference rates | **Not implemented** (Reference-only; no hospital-specific tariffs) |
| **Provider Comparison** (hospital metadata & specialty overlap) | No code | 233 hospitals with metadata & specialty codes | **Not implemented** (Metadata-only; no facility prices/ratings) |
| **Symptom-Based Specialty Navigation** (non-diagnostic routing) | No code | Requires curated symptom-to-PMJAY-code/category mapping table | **Not implemented** (Needs curated code label mapping) |
| **AI Healthcare Assistant** (grounded RAG/tool assistant) | No code | Can ground against ingested PostgreSQL reference tables | **Not implemented** (Needs LLM key + strict guardrails) |
| **Source Transparency** | No code | 5 provenance records in `sources.csv`, linked by `source_id` | **Not implemented** (Data ready) |
| **Authentication & Security** | No code | Supabase Auth JWT validation can protect user-saved items | **Not implemented** (Infra ready when Supabase project connected) |
| **Doctor–Hospital Affiliation Lookup** | No code | `doctor_hospital_affiliations.csv` has **0 records** | **Blocked by missing data** |
| **Verified Hospital Accreditations (NABH/NABL)** | No code | `accreditations.csv` has **0 records** | **Blocked by missing data** |
| **Map Pins, Geocoding & Radius ("Near Me") Search** | No code | `facility_locations.csv` has **0/233** coordinates/addresses/PIN codes | **Blocked by missing data** |

---

## Task 2 — Complete Dataset Audit

All 10 CSV files inside `D:\PROGRAMING FILE\Arogyaone\Dataset\Arogyaone_Final_Dataset.zip` were inspected read-only using Python `zipfile` and `pandas` (`3.0.1`). No prior dataset report exists in the repository; all statistics below come directly from the archive files.

### 2.1 Archive Inventory Overview

| # | File Name | Size (Bytes) | Rows | Cols | Primary Key | Source ID(s) | Classification |
| :---: | :--- | ---: | ---: | ---: | :--- | :--- | :--- |
| 1 | `sources.csv` | 603 | 5 | 6 | `source_id` | — | Source Provenance Metadata |
| 2 | `hospitals.csv` | 40,875 | 233 | 16 | `hospital_id` | `SRC_HOSP_MP` | Government Empaneled Facility Registry |
| 3 | `facility_locations.csv` | 12,767 | 233 | 9 | `hospital_id` | `SRC_HOSP_MP` | Facility Geographic Metadata (Sparse) |
| 4 | `doctors.csv` | 24,218 | 156 | 9 | `doctor_id` | `SRC_DOC_ABDM` | Government Healthcare Professional Registry |
| 5 | `doctor_hospital_affiliations.csv` | 87 | 0 | 6 | `affiliation_id` | — | Empty Junction Table (Unpopulated) |
| 6 | `accreditations.csv` | 120 | 0 | 8 | `accreditation_id` | — | Empty Accreditation Table (Unpopulated) |
| 7 | `medical_services.csv` | 19,435 | 159 | 6 | `service_id` | `SRC_DIAG_LIST` | Diagnostic Service Catalog |
| 8 | `diagnostic_prices.csv` | 13,272 | 159 | 9 | `diagnostic_id` | `SRC_DIAG_LIST` | Reference Diagnostic Tariff |
| 9 | `procedure_prices.csv` | 279,613 | 1,856 | 11 | `procedure_id` | `SRC_CGHS_BPL` | CGHS Reference Package Tariff |
| 10 | `medicine_prices.csv` | 275,750 | 2,453 | 9 | `drug_code` | `SRC_PMBI_MRP` | PMBI Reference Medicine MRP |

---

### 2.2 Per-File Detailed Audit

#### 1. `Arogyaone_Final_Dataset/sources.csv`
- **Records / Columns:** 5 rows, 6 columns
- **Columns & Observed Types:**
  - `source_id` (`str`, max_len=13, 0 nulls, 5 unique) — **PK valid**
  - `source_name` (`str`, max_len=68, 0 nulls, 5 unique)
  - `original_url` (`float64`/empty, 5/5 nulls, max_len=0)
  - `collection_date` (`str`, 4/5 nulls; `'2026-12-20'` on `SRC_HOSP_MP`)
  - `effective_date` (`str`, 4/5 nulls; `'2024-02-01'` on `SRC_CGHS_BPL`)
  - `source_type` (`str`, max_len=19, 0 nulls, 3 unique: `government_registry` [2], `reference_tariff` [2], `product_mrp_list` [1])
- **Duplicates:** 0 exact duplicates, 0 PK duplicates.
- **Geographic Coverage:** Multi-scope (MP district hospital exports, national ABDM sample, Bhopal CGHS PDF, national PMBI MRP PDF, user-supplied diagnostic list).
- **Full Contents:**
  1. `SRC_HOSP_MP`: `Hospitals_and_healthcare_facilities.zip (19 + 3 MP district exports)` (`government_registry`, collected `2026-12-20`)
  2. `SRC_DOC_ABDM`: `ABDM Healthcare Professionals Registry (deduplicated by HP-ID)` (`government_registry`)
  3. `SRC_DIAG_LIST`: `User-supplied Laboratory & Radiology Standard Price List` (`reference_tariff`)
  4. `SRC_CGHS_BPL`: `CGHS Package Rate List, Bhopal (1,856 procedures/investigations PDF)` (`reference_tariff`, effective `2024-02-01`)
  5. `SRC_PMBI_MRP`: `PMBI Product List PDF (195 pages, 2,453 products, Sr. No. 1-2453)` (`product_mrp_list`)

---

#### 2. `Arogyaone_Final_Dataset/hospitals.csv`
- **Records / Columns:** 233 rows, 16 columns
- **Columns & Observed Types / Missing Values:**
  - `hospital_id` (`str`, max_len=13, 0 nulls, 233 unique) — **PK valid**
  - `source_serial_no` (`int64`, range 1–233, 0 nulls, 233 unique)
  - `hospital_name` (`str`, max_len=61, 0 nulls, 233 unique)
  - `district` (`str`, max_len=11, 0 nulls, 22 unique)
  - `state` (`str`, max_len=14, 0 nulls, 1 unique: `'MADHYA PRADESH'`)
  - `hospital_type` (`str`, max_len=23, 0 nulls, 3 unique: `'Public'`: 210, `'Private(For Profit)'`: 20, `'Private(Not For Profit)'`: 3)
  - `empanelment_type` (`str`, max_len=9, 0 nulls, 2 unique: `'PMJAY'`: 231, `'Only CGHS'`: 2)
  - `hospital_contact` (`int64`, 10-digit phone numbers, 0 nulls, 221 unique — **12 duplicate phone numbers** shared across public CHCs in the same district, e.g., `CHC BHANDER` & `CHC BADONI` in Datia, `CHC SONKATCH` & `Community Health Center Tonkkhurd` in Dewas)
  - `application_status` (`str`, max_len=33, 0 nulls, 1 unique: `'Hospital Approved for Empanelment'`)
  - `specialities_selected` (`str`, max_len=78, 0 nulls, 105 unique pipe-delimited combinations, 52 distinct codes)
  - `current_specialities` (`str`, max_len=96, 0 nulls, 131 unique pipe-delimited combinations, 53 distinct codes)
  - `upgraded_specialities` (`str`, max_len=41, **173/233 nulls**, 35 unique pipe-delimited combinations, 35 distinct codes)
  - `onboarded_convergence_scheme` (`bool`, 0 nulls, 1 unique: `False` for all 233 rows)
  - `submitted_date` (`float64`/empty, **233/233 nulls**)
  - `status_updated_date` (`float64`/empty, **233/233 nulls**)
  - `source_id` (`str`, max_len=11, 0 nulls, 1 unique: `'SRC_HOSP_MP'`) — **FK valid** (0 orphans against `sources.source_id`)
- **Duplicates:** 0 exact row duplicates; 0 PK duplicates.
- **Geographic Coverage:** **Madhya Pradesh only** across **22 districts** (`Hoshangabad`: 21, `Indore`: 20, `Rewa`: 17, `Rajgarh`: 16, `Sehore`: 16, `Bhopal`: 14, `Betul`: 11, `Chhatarpur`: 11, `Bhind`: 10, `Chhindwara`: 10, `Dewas`: 10, `Harda`: 10, `Balaghat`: 9, `Barwani`: 8, `Damoh`: 8, `Gwalior`: 8, `Alirajpur`: 7, `Anuppur`: 7, `Datia`: 6, `Ashok Nagar`: 5, `Burhanpur`: 5, `Agar Malwa`: 4).
- **Sample Records:**
  - `HOSP23G02075` | `DISTRICT HOSPITAL AGAR MALWA` | `Agar Malwa`, `MADHYA PRADESH` | `Public` | `PMJAY` | `M1|M7|M2|M3|S1|S16|S3|S4|S5`
  - `HOSP23G09539` | `CHC SUSNER` | `Agar Malwa`, `MADHYA PRADESH` | `Public` | `PMJAY` | `M1|M7|M2|S4|S5|S6`
  - `HOSP23G115186` | `CHC NALKHEDA` | `Agar Malwa`, `MADHYA PRADESH` | `Public` | `PMJAY` | current: `M1|M7|ER|ID|MP|NA|SG|SO`, upgraded: `ER|ID|MP|NA|SG|SO`
- **Classification & Provenance:** Government registry (`SRC_HOSP_MP`).

---

#### 3. `Arogyaone_Final_Dataset/facility_locations.csv`
- **Records / Columns:** 233 rows, 9 columns (strict 1:1 companion to `hospitals.csv`)
- **Columns & Observed Types / Missing Values:**
  - `hospital_id` (`str`, max_len=13, 0 nulls, 233 unique) — **PK & FK valid** (0 orphans against `hospitals.hospital_id`, 100% 1:1 coverage)
  - `address` (`float64`/empty, **233/233 nulls**)
  - `locality` (`float64`/empty, **233/233 nulls**)
  - `district` (`str`, max_len=11, 0 nulls, 22 unique — 100% exact match with `hospitals.district`)
  - `state` (`str`, max_len=14, 0 nulls, 1 unique: `'MADHYA PRADESH'` — 100% exact match with `hospitals.state`)
  - `pin_code` (`float64`/empty, **233/233 nulls**)
  - `latitude` (`float64`/empty, **233/233 nulls**)
  - `longitude` (`float64`/empty, **233/233 nulls**)
  - `source_id` (`str`, max_len=11, 0 nulls, 1 unique: `'SRC_HOSP_MP'`) — **FK valid**
- **Duplicates:** 0 exact row duplicates; 0 PK duplicates.
- **Geographic Coverage:** 22 districts of Madhya Pradesh; **zero street addresses, localities, PIN codes, or lat/lng coordinates**.
- **Sample Records:**
  - `HOSP23G02075` | `address=NULL`, `locality=NULL`, `district='Agar Malwa'`, `state='MADHYA PRADESH'`, `pin_code=NULL`, `latitude=NULL`, `longitude=NULL`

---

#### 4. `Arogyaone_Final_Dataset/doctors.csv`
- **Records / Columns:** 156 rows, 9 columns
- **Columns & Observed Types / Missing Values:**
  - `doctor_id` (`str`, max_len=17, 0 nulls, 156 unique) — **PK valid** (`doctor_id == hp_id` for 156/156 rows, ABDM HP-ID format e.g. `71-5603-1670-8145`)
  - `hp_id` (`str`, max_len=17, 0 nulls, 156 unique)
  - `registration_number` (`str`, max_len=21, 0 nulls, 156 unique)
  - `doctor_name` (`str`, max_len=23, 0 nulls, 144 unique — 23 rows share 11 common names across distinct registration numbers/councils, e.g., `Zoya Khan` as Allopathic Doctor vs Pharmacist)
  - `doctor_category` (`str`, max_len=23, 0 nulls, 6 unique: `'Doctor (Allopathic)'`: 41, `'Nurse'`: 33, `'AYUSH - Ayurvedic/Unani'`: 28, `'Pharmacist'`: 27, `'AYUSH - Homoeopathy'`: 14, `'Dentist'`: 13)
  - `registering_council` (`str`, max_len=84, 0 nulls, 16 unique)
  - `registration_year` (`float64`, **16/156 nulls** [Nurse: 10, AYUSH-Ayurvedic/Unani: 3, Allopathic: 1, Dentist: 1, Homoeopathy: 1], range `1984`–`2026`, 32 unique values)
  - `source_note` (`float64`/empty, **156/156 nulls**)
  - `source_id` (`str`, max_len=12, 0 nulls, 1 unique: `'SRC_DOC_ABDM'`) — **FK valid**
- **Duplicates:** 0 exact row duplicates; 0 PK duplicates.
- **Geographic Coverage:** Inferred primarily Madhya Pradesh via registering councils (138/156 MP councils: MP Nursing 30, MP Medical 29, MP Ayurvedic/Unani 27, MP Pharmacy 26, MP Dental 13, MP Homoeopathy 13), plus 18 records from Delhi (4), Rajasthan (6), UP (2), Haryana (2), Maharashtra (1), NMC (1), Chhattisgarh (1), Gujarat (1). **No explicit city, district, state, or hospital column exists.**
- **Critical Constraint:** Doctors are **not linked** to any hospital. Must not be falsely associated with hospitals in `hospitals.csv`.
- **Sample Records:**
  - `71-5603-1670-8145` | `Zulquarnain` | `Doctor (Allopathic)` | `Uttar Pradesh Medical Council` | `2018`
  - `71-6652-7364-3316` | `Zuel Qarnen Khan` | `Doctor (Allopathic)` | `Delhi Medical Council` | `2022`
  - `71-3222-2301-5464` | `Zoya Laiq Khan` | `Doctor (Allopathic)` | `Madhya Pradesh Medical Council (...)` | `2024`

---

#### 5. `Arogyaone_Final_Dataset/doctor_hospital_affiliations.csv`
- **Records / Columns:** **0 rows**, 6 columns
- **Columns:** `['affiliation_id', 'doctor_id', 'hospital_id', 'affiliation_source', 'verification_status', 'source_id']`
- **Data Types / Nulls / Duplicates:** Empty table (schema-only placeholder).
- **PK / FK Design:** `affiliation_id` (PK), `doctor_id -> doctors.doctor_id`, `hospital_id -> hospitals.hospital_id`, `source_id -> sources.source_id`.
- **Rule:** Must remain empty in database until verified affiliation records are obtained.

---

#### 6. `Arogyaone_Final_Dataset/accreditations.csv`
- **Records / Columns:** **0 rows**, 8 columns
- **Columns:** `['accreditation_id', 'hospital_id', 'accreditation_type', 'accreditation_number', 'valid_from', 'valid_to', 'source_id', 'verification_status']`
- **Data Types / Nulls / Duplicates:** Empty table (schema-only placeholder).
- **PK / FK Design:** `accreditation_id` (PK), `hospital_id -> hospitals.hospital_id`, `source_id -> sources.source_id`.
- **Rule:** Must remain empty in database until verified NABH/NABL/NQAS accreditation records are obtained.

---

#### 7. `Arogyaone_Final_Dataset/medical_services.csv`
- **Records / Columns:** 159 rows, 6 columns
- **Columns & Observed Types / Missing Values:**
  - `service_id` (`str`, max_len=13, 0 nulls, 159 unique) — **PK valid** (`SVC_DIAG_0001`–`SVC_DIAG_0159`)
  - `service_type` (`str`, max_len=10, 0 nulls, 2 unique: `'Laboratory'`: 94, `'Radiology'`: 65)
  - `category` (`str`, max_len=30, 0 nulls, 21 unique, e.g., `'CT Plain'`: 29, `'Liver / Kidney / Metabolic'`: 15, `'Hormones & Endocrine'`: 15, `'Hematology'`: 10, `'Infection Serology'`: 10, `'CT Contrast'`: 9, `'Ultrasound'`: 9)
  - `service_name` (`str`, max_len=43, 0 nulls, 159 unique)
  - `patient_guide` (`str`, max_len=68, 0 nulls, 22 unique)
  - `source_id` (`str`, max_len=13, 0 nulls, 1 unique: `'SRC_DIAG_LIST'`) — **FK valid**
- **Duplicates:** 0 exact row duplicates; 0 PK duplicates.
- **Geographic Coverage:** Unspecified / general reference catalog (`SRC_DIAG_LIST`).
- **Sample Records:**
  - `SVC_DIAG_0001` | `Laboratory` | `Glucose & Diabetes` | `BLOOD SUGAR FBS,PPBS,RBS` | `Glucose control and diabetes-related biochemical testing.`

---

#### 8. `Arogyaone_Final_Dataset/diagnostic_prices.csv`
- **Records / Columns:** 159 rows, 9 columns
- **Columns & Observed Types / Missing Values:**
  - `diagnostic_id` (`str`, max_len=9, 0 nulls, 159 unique) — **PK valid** (`DIAG_0001`–`DIAG_0159`)
  - `service_id` (`str`, max_len=13, 0 nulls, 159 unique) — **FK valid** (1:1 with `medical_services.service_id`, 0 orphans, 0 unmatched)
  - `price` (`float64`, **1/159 null** [`DIAG_0042`], min=₹50.0, max=₹8,000.0, mean=₹1,656.65, 0 zeros, 0 negatives)
  - `currency` (`str`, max_len=3, 0 nulls, 1 unique: `'INR'`)
  - `price_type` (`str`, max_len=23, 0 nulls, 1 unique: `'reference_standard_rate'`)
  - `is_price_missing` (`bool`, 0 nulls, 2 unique: `False`: 158, `True`: 1 — 100% consistent with `price IS NULL`)
  - `remarks` (`str`, max_len=32, 155/159 nulls; `'Per film'`: 2, `'Per test (each)'`: 1, `'Charge not listed in source data'`: 1)
  - `source_id` (`str`, max_len=13, 0 nulls, 1 unique: `'SRC_DIAG_LIST'`) — **FK valid**
  - `effective_date` (`float64`/empty, **159/159 nulls**)
- **Duplicates:** 0 exact row duplicates; 0 PK duplicates.
- **Special Anomaly:** `DIAG_0042` (`SVC_DIAG_0042`) has `price = NULL`, `is_price_missing = True`, `remarks = 'Charge not listed in source data'`. Must remain `NULL`, never `0`.
- **Sample Records:**
  - `DIAG_0001` | `SVC_DIAG_0001` | `50.0` `INR` | `reference_standard_rate` | `is_price_missing=False` | `Per test (each)`

---

#### 9. `Arogyaone_Final_Dataset/procedure_prices.csv`
- **Records / Columns:** 1,856 rows, 11 columns
- **Columns & Observed Types / Missing Values:**
  - `procedure_id` (`str`, max_len=9, 0 nulls, 1,856 unique) — **PK valid** (`CGHS_0001`–`CGHS_1856`)
  - `cghs_sr_no` (`int64`, range 1–1,856, 0 nulls, 1,856 unique)
  - `procedure_name` (`str`, max_len=160, 0 nulls, 1,855 unique — 1 duplicate name `'Serum Iron'` appears in two distinct CGHS sections: `CGHS_1457` under `LABORATORY MEDICINE / BIO-CHEMISTRY` [₹81/₹93] and `CGHS_1515` under `Nutritional Markers` [₹90/₹104])
  - `section` (`str`, max_len=95, 0 nulls, 64 unique sections)
  - `non_nabh_rate` (`float64`, **28/1,856 nulls**, min=₹13.0, max=₹1,284,000.0, mean=₹12,231.94, 0 zeros, 0 negatives)
  - `nabh_rate` (`float64`, **28/1,856 nulls**, min=₹15.0, max=₹1,284,000.0, mean=₹13,967.61, 0 zeros, 0 negatives; always `nabh_rate >= non_nabh_rate`)
  - `currency` (`str`, max_len=3, 0 nulls, 1 unique: `'INR'`)
  - `remarks` (`str`, max_len=65, 1,714/1,856 nulls, 31 unique values, e.g., `'w.e.f. 1.02.2024'`, `'w.e.f. 19.12.2023'`, `'Non-NABH: per eye'`)
  - `is_deleted_or_cross_ref` (`bool`, 0 nulls, `False`: 1,828, `True`: 28 — 100% consistent with both `non_nabh_rate` and `nabh_rate` being `NULL`)
  - `reference_classification` (`str`, max_len=19, 0 nulls, 1 unique: `'cghs_reference_rate'`)
  - `source_id` (`str`, max_len=12, 0 nulls, 1 unique: `'SRC_CGHS_BPL'`) — **FK valid**
- **Duplicates:** 0 exact row duplicates; 0 PK duplicates.
- **Geographic Coverage:** CGHS Bhopal reference tariff (`SRC_CGHS_BPL`, effective `2024-02-01`).
- **Rule:** Must always be labeled as **CGHS Bhopal Reference Rates**, not facility-specific hospital prices.
- **Sample Records:**
  - `CGHS_0001` | `1` | `Consultation OPD` | `General` | Non-NABH: `350.0` | NABH: `350.0` | `cghs_reference_rate`
  - `CGHS_0384` | `384` | `Muscle Biopsy (See CGHS rate code 1724)` | `Biopsies` | `NULL` / `NULL` | `is_deleted_or_cross_ref=True`

---

#### 10. `Arogyaone_Final_Dataset/medicine_prices.csv`
- **Records / Columns:** 2,453 rows, 9 columns
- **Columns & Observed Types / Missing Values:**
  - `drug_code` (`int64`, range 1–9,073, 0 nulls, 2,453 unique) — **PK valid**
  - `source_sr_no` (`int64`, range 1–2,453, 0 nulls, 2,453 unique)
  - `generic_name` (`str`, max_len=200, 0 nulls, 2,444 unique — 9 duplicate generic names differ by `unit_size`, except 1 exact `(generic_name, unit_size)` pair: `drug_code` `1738` [₹18.75] and `2040` [₹30.94] for `'L-Ornithine L- Aspartate 150mg and Pancreatin 100mg Tablets'` `10's`)
  - `unit_size` (`str`, max_len=79, 0 nulls, 375 unique)
  - `mrp` (`float64`, 0 nulls, min=₹0.0, max=₹12,180.0, mean=₹111.93, **353 zeros**, 0 negatives)
  - `currency` (`str`, max_len=3, 0 nulls, 1 unique: `'INR'`)
  - `is_zero_mrp` (`bool`, 0 nulls, `False`: 2,100, `True`: 353 — 100% consistent with `mrp == 0.0`)
  - `price_classification` (`str`, max_len=18, 0 nulls, 1 unique: `'pmbi_reference_mrp'`)
  - `source_id` (`str`, max_len=12, 0 nulls, 1 unique: `'SRC_PMBI_MRP'`) — **FK valid**
- **Duplicates:** 0 exact row duplicates; 0 PK duplicates.
- **Geographic Coverage:** National PMBI (Pradhan Mantri Bhartiya Janaushadhi Pariyojana) reference MRP list.
- **Rule:** The 353 `is_zero_mrp = True` records (`mrp = 0.0`) must **never** be presented as free medicines (`₹0`). They indicate MRP not published/unlisted in the PMBI PDF and must be excluded from numeric cost totals while surfaced with an explanatory notice.
- **Sample Records:**
  - `1` | `Aceclofenac 100mg and Paracetamol 325mg Tablets` | `10's` | `10.32` `INR` | `is_zero_mrp=False`
  - `701` | `Pilocarpine Eye Drops IP 2% W/V` | `10 ml Vial` | `0.0` `INR` | `is_zero_mrp=True`

---

### 2.3 Cross-Table Referential Integrity Summary

| Relationship Checked | Validated Rows | Orphan / Invalid Count | Notes |
| :--- | ---: | ---: | :--- |
| `hospitals.source_id -> sources.source_id` | 233 | **0** | All `'SRC_HOSP_MP'` |
| `facility_locations.hospital_id -> hospitals.hospital_id` | 233 | **0** | Exact 1:1 parity; district & state 100% match |
| `facility_locations.source_id -> sources.source_id` | 233 | **0** | All `'SRC_HOSP_MP'` |
| `doctors.source_id -> sources.source_id` | 156 | **0** | All `'SRC_DOC_ABDM'` |
| `medical_services.source_id -> sources.source_id` | 159 | **0** | All `'SRC_DIAG_LIST'` |
| `diagnostic_prices.service_id -> medical_services.service_id` | 159 | **0** | Exact 1:1 parity |
| `diagnostic_prices.source_id -> sources.source_id` | 159 | **0** | All `'SRC_DIAG_LIST'` |
| `procedure_prices.source_id -> sources.source_id` | 1,856 | **0** | All `'SRC_CGHS_BPL'` |
| `medicine_prices.source_id -> sources.source_id` | 2,453 | **0** | All `'SRC_PMBI_MRP'` |
| `doctor_hospital_affiliations.*` | 0 | **0** | Empty table; preserved empty |
| `accreditations.*` | 0 | **0** | Empty table; preserved empty |

---

## Task 3 — System Architecture

### 3.1 Architectural Style: Modular Monolith

Given a ~5,090-row reference dataset and hackathon timeline constraints, a **single-service modular monolith** in Python + FastAPI deployed on Render against Supabase PostgreSQL provides optimal velocity, zero distributed-systems overhead, and clean domain boundaries.

```text
+-------------------------------------------------------------------------+
|                        Frontend Client (React / Next.js)                |
+------------------------------------+------------------------------------+
                                     | HTTPS / REST JSON
                                     v
+-------------------------------------------------------------------------+
|                Render Web Service — FastAPI Modular Monolith            |
|  +-----------------+  +--------------------+  +----------------------+  |
|  |   API Routers   |  |   Auth & Security  |  |  Middleware / CORS / |  |
|  |   (/api/v1/*)   |  | (Supabase JWT/JWKS)|  |  Rate Limit / Errors |  |
|  +--------+--------+  +---------+----------+  +----------------------+  |
|           |                     |                                       |
|  +--------v---------------------v------------------------------------+  |
|  |                         Domain Services                           |  |
|  |  - facilities_service      - pricing_service (diag/proc/med)      |  |
|  |  - professionals_service   - cost_estimator_service               |  |
|  |  - services_service        - comparison_service                   |  |
|  |  - symptom_nav_service     - ai_assistant_service (RAG/Tools)     |  |
|  |  - sources_service         - user_workspace_service (optional)    |  |
|  +---------------------------------+---------------------------------+  |
|                                    |                                    |
|  +---------------------------------v---------------------------------+  |
|  |               SQLAlchemy 2.0 ORM + Pydantic v2 + Alembic          |  |
|  +---------------------------------+---------------------------------+  |
+------------------------------------+------------------------------------+
                                     | TLS (psycopg / asyncpg)
         +---------------------------+---------------------------+
         v                                                       v
+----------------------------------+             +------------------------+
|       Supabase PostgreSQL        |             |  External LLM API      |
|  - 10 Dataset Tables             |             |  (Gemini / OpenAI)     |
|  - pg_trgm / GIN Search Indexes  |             |  Only for AI Assistant |
|  - Supabase Auth (auth.users)    |             +------------------------+
+----------------------------------+
```

### 3.2 Recommended Stack

| Layer | Technology | Rationale |
| :--- | :--- | :--- |
| **Runtime** | Python 3.12 | Target production runtime on Render (note: local dev has Python 3.14.0; pin `3.12` in `.python-version` / `runtime.txt` for wheel compatibility with `pydantic`, `asyncpg`/`psycopg`) |
| **Web Framework** | FastAPI + Uvicorn/Gunicorn | Automatic OpenAPI 3.1 docs, Pydantic v2 validation, async request handling |
| **Database** | Supabase PostgreSQL 15+ | Managed Postgres, built-in `pg_trgm` & `tsvector` full-text search (eliminates Redis/Elasticsearch), connection pooler (Supavisor) |
| **ORM & Migrations** | SQLAlchemy 2.0 + Alembic | Explicit declarative models, clean migrations, parameterized queries |
| **Validation** | Pydantic v2 (`pydantic-settings`) | Strict response envelopes, null/zero-MRP serialization guards, typed env config |
| **Authentication** | Supabase Auth (JWT via JWKS / HS256) | Zero custom password storage; optional for saved estimates/comparisons; public discovery endpoints stay open |
| **Deployment** | Render Web Service | Single service with `/health` probe, Alembic migration pre-deploy or startup command, zero extra infra |

### 3.3 Module-by-Module Design

1. **Hospital Discovery (`facilities` module):**
   - Queries `hospitals` joined 1:1 with `facility_locations` and `sources`.
   - Supports filtering by `district`, `hospital_type`, `empanelment_type`, `specialty_code` (via GIN-indexed `TEXT[]` parsed from `current_specialities`), `has_upgrades`, and `q` (fuzzy `pg_trgm` / `ILIKE` on `hospital_name`).
   - Returns `location` object with explicit `null` for missing `address`, `locality`, `pin_code`, `latitude`, `longitude`, plus `has_coordinates: false`.
   - Includes `accreditations_count: 0` and `linked_professionals_count: 0` (dynamically queried from `accreditations` / `doctor_hospital_affiliations`, never mocked).
2. **Healthcare Professional Search (`professionals` module):**
   - Queries `doctors` joined with `sources`.
   - Supports filtering by `category` (`Doctor (Allopathic)`, `Nurse`, `Pharmacist`, `Dentist`, `AYUSH - Ayurvedic/Unani`, `AYUSH - Homoeopathy`), `registering_council`, `registration_year_min/max`, and `q` (`doctor_name` or `registration_number`).
   - Explicit response field `hospital_affiliations: []` and `affiliation_data_available: false` when `doctor_hospital_affiliations` has 0 rows — **never infers hospital affiliation from council or name**.
3. **Medical Service Discovery & Diagnostic Prices (`services` & `diagnostics` modules):**
   - Queries `medical_services` + 1:1 `diagnostic_prices` + `sources`.
   - Filters by `service_type` (`Laboratory`, `Radiology`), `category` (21 categories), `price_min/max`, `exclude_missing_price`, and `q`.
   - Preserves `price: null` and `is_price_missing: true` on `DIAG_0042` with `price_status: "not_listed"`.
4. **Procedure Prices (`procedures` module):**
   - Queries `procedure_prices` + `sources`.
   - Filters by `section` (64 sections), `include_deleted_or_cross_ref` (default `false`), `nabh_rate_max`, `non_nabh_rate_max`, and `q`.
   - Always attaches `reference_classification: "cghs_reference_rate"` and `tariff_scope: "CGHS Bhopal Reference Rate (Not hospital-specific)"`.
5. **Medicine Search (`medicines` module):**
   - Queries `medicine_prices` + `sources`.
   - Filters by `exclude_zero_mrp` (default `false`, or client-selectable), `mrp_min/max`, and `q` (`generic_name` via `pg_trgm` GIN index).
   - Computes `mrp_status`: `"available"` when `is_zero_mrp=false`, `"not_published_zero_mrp"` when `is_zero_mrp=true`, with explicit flag preventing UI display as "Free".
6. **Healthcare Cost Estimation (`cost_estimator` module):**
   - Pure calculation service accepting arrays of `procedure_ids` (with `rate_tier`: `non_nabh` | `nabh`), `diagnostic_ids`, and `medicine_items` (`drug_code`, `quantity`).
   - Aggregates **only** priced items (`price IS NOT NULL`, `is_deleted_or_cross_ref = false`, `is_zero_mrp = false`) into `subtotal_procedures`, `subtotal_diagnostics`, `subtotal_medicines`, and `estimated_reference_total`.
   - Lists any unpriced items (`DIAG_0042`, deleted CGHS codes, or `is_zero_mrp = true` medicines) in an `unpriced_items` array so totals are never silently skewed to ₹0.
   - Attaches mandatory `disclaimer` noting that totals combine CGHS Bhopal reference rates, standard diagnostic rates, and PMBI generic MRPs rather than live hospital bills.
7. **Provider Comparison (`comparisons` module):**
   - Accepts 2–5 `hospital_id` values.
   - Returns side-by-side matrix of `hospital_type`, `empanelment_type`, `district`, `state`, `hospital_contact`, `current_specialities`, `upgraded_specialities`, `shared_specialties`, `unique_specialties`, verified `accreditations` (empty list currently), and `missing_data_notices` (explaining lack of hospital-specific prices, coordinates, and doctor rosters).
8. **Symptom-Based Specialty Navigation (`navigation` module):**
   - Deterministic, curated mapping engine (JSON/YAML rule table in backend config, no ML hallucination risk) mapping common non-emergency symptom keywords/clusters (e.g., `"chest pain"`, `"blurry vision"`, `"joint pain"`, `"fever"`, `"kidney stone"`, `"pregnancy"`) to:
     - Relevant medical specialty labels & PMJAY code hints (clearly tagged when unverified against an external PMJAY dictionary),
     - Matching `medical_services.category` values & `procedure_prices.section` values,
     - Filtered matching hospitals in a requested `district`.
   - Always returns `is_medical_diagnosis: false` and a clear triage/non-diagnosis disclaimer.
9. **AI Healthcare Assistant (`assistant` module):**
   - Uses a strict **Database-Grounded Tool/Retrieval Pattern**: extracts entities/intent -> queries PostgreSQL read-only services -> passes *only* retrieved DB rows + dataset constraints into the LLM prompt -> returns answer with structured `citations` (`source_id`, `entity_type`, `entity_id`) and `disclaimers`.
   - System prompt enforces: zero diagnosis/prescribing, no claiming a doctor works at a hospital, no calling `is_zero_mrp` drugs "free", no inventing hospital coordinates or hospital-specific billing rates.
10. **Source Transparency (`sources` module):**
    - Dedicated `/api/v1/sources` endpoints + lightweight `source` summary (`source_id`, `source_name`, `source_type`, `effective_date`) embedded or linkable on every catalog entity.
11. **Authentication & Security (`auth` & `security`):**
    - Public read-only catalog & calculation endpoints require **no login** (ideal for hackathon demo & citizen transparency).
    - Optional user features (saving cost estimates or hospital comparisons) validate `Authorization: Bearer <supabase_jwt>` against Supabase JWKS/JWT secret and bind rows to `user_id` (`UUID`).
    - Security baseline: strict CORS allowlist, Pydantic input bounds (`page_size <= 100`, max 5 comparison IDs), SQLAlchemy bound parameters, slowapi/in-memory rate limiting on `/assistant/query`, and secret redaction in logs.

---

## Task 4 — Database Design (PostgreSQL / Supabase)

### 4.1 Entity-Relationship Diagram

```mermaid
erDiagram
    sources ||--o{ hospitals : "provenance (source_id)"
    sources ||--o{ facility_locations : "provenance (source_id)"
    sources ||--o{ doctors : "provenance (source_id)"
    sources ||--o{ doctor_hospital_affiliations : "provenance (source_id)"
    sources ||--o{ accreditations : "provenance (source_id)"
    sources ||--o{ medical_services : "provenance (source_id)"
    sources ||--o{ diagnostic_prices : "provenance (source_id)"
    sources ||--o{ procedure_prices : "provenance (source_id)"
    sources ||--o{ medicine_prices : "provenance (source_id)"

    hospitals ||--|| facility_locations : "has 1:1 location"
    hospitals ||--o{ doctor_hospital_affiliations : "empty in dataset"
    doctors ||--o{ doctor_hospital_affiliations : "empty in dataset"
    hospitals ||--o{ accreditations : "empty in dataset"
    medical_services ||--|| diagnostic_prices : "has 1:1 reference price"
```

> **Note:** No foreign key exists between `doctors` and `hospitals` except through the currently empty `doctor_hospital_affiliations` table. `diagnostic_prices` and `procedure_prices` are reference tariff catalogs and do **not** have a foreign key to `hospitals`.

---

### 4.2 Table Specifications (Derived Directly from CSV Headers)

Enable PostgreSQL extension `pg_trgm` (`CREATE EXTENSION IF NOT EXISTS pg_trgm;`) in the initial Alembic migration for fast case-insensitive substring/fuzzy search across names.

#### 1. `sources`
| Column | PostgreSQL Type | Nullable | Constraints / Default | Notes |
| :--- | :--- | :---: | :--- | :--- |
| `source_id` | `VARCHAR(32)` | `NOT NULL` | `PRIMARY KEY` | e.g., `SRC_HOSP_MP` |
| `source_name` | `TEXT` | `NOT NULL` | — | Official provenance description |
| `original_url` | `TEXT` | `NULL` | — | Currently 100% NULL in CSV |
| `collection_date` | `DATE` | `NULL` | — | ISO date (`2026-12-20` on `SRC_HOSP_MP`) |
| `effective_date` | `DATE` | `NULL` | — | ISO date (`2024-02-01` on `SRC_CGHS_BPL`) |
| `source_type` | `VARCHAR(32)` | `NOT NULL` | `CHECK (source_type IN ('government_registry','reference_tariff','product_mrp_list'))` | Provenance classification |

#### 2. `hospitals`
| Column | PostgreSQL Type | Nullable | Constraints / Default | Notes |
| :--- | :--- | :---: | :--- | :--- |
| `hospital_id` | `VARCHAR(32)` | `NOT NULL` | `PRIMARY KEY` | e.g., `HOSP23G02075` |
| `source_serial_no` | `INTEGER` | `NOT NULL` | `UNIQUE` | Range `1`–`233` |
| `hospital_name` | `VARCHAR(200)` | `NOT NULL` | — | Indexed with `gin_trgm_ops` |
| `district` | `VARCHAR(64)` | `NOT NULL` | — | 22 MP districts |
| `state` | `VARCHAR(64)` | `NOT NULL` | — | `'MADHYA PRADESH'` |
| `hospital_type` | `VARCHAR(48)` | `NOT NULL` | — | `Public`, `Private(For Profit)`, `Private(Not For Profit)` |
| `empanelment_type` | `VARCHAR(32)` | `NOT NULL` | — | `PMJAY`, `Only CGHS` |
| `hospital_contact` | `VARCHAR(20)` | `NOT NULL` | — | Stored as `VARCHAR` (not `BIGINT`) to preserve phone formatting; non-unique (12 shared district CHC lines) |
| `application_status` | `VARCHAR(64)` | `NOT NULL` | — | `'Hospital Approved for Empanelment'` |
| `specialities_selected` | `TEXT` | `NOT NULL` | — | Raw pipe-delimited string |
| `current_specialities` | `TEXT` | `NOT NULL` | — | Raw pipe-delimited string |
| `upgraded_specialities` | `TEXT` | `NULL` | — | 173/233 NULL |
| `current_specialty_codes` | `TEXT[]` | `NOT NULL` | `DEFAULT '{}'` | **Derived ingestion column** (`string_to_array(current_specialities, '\|')`) for fast GIN `@>` array filtering without altering raw column |
| `onboarded_convergence_scheme` | `BOOLEAN` | `NOT NULL` | `DEFAULT FALSE` | All `FALSE` in dataset |
| `submitted_date` | `DATE` | `NULL` | — | 233/233 NULL |
| `status_updated_date` | `DATE` | `NULL` | — | 233/233 NULL |
| `source_id` | `VARCHAR(32)` | `NOT NULL` | `REFERENCES sources(source_id)` | All `SRC_HOSP_MP` |

- **Indexes:**
  - `idx_hospitals_district_type` (`district`, `hospital_type`)
  - `idx_hospitals_empanelment` (`empanelment_type`)
  - `idx_hospitals_name_trgm` `GIN (hospital_name gin_trgm_ops)`
  - `idx_hospitals_specialty_codes` `GIN (current_specialty_codes)`

#### 3. `facility_locations`
| Column | PostgreSQL Type | Nullable | Constraints / Default | Notes |
| :--- | :--- | :---: | :--- | :--- |
| `hospital_id` | `VARCHAR(32)` | `NOT NULL` | `PRIMARY KEY, REFERENCES hospitals(hospital_id) ON DELETE CASCADE` | 1:1 with `hospitals` |
| `address` | `TEXT` | `NULL` | — | 233/233 NULL |
| `locality` | `VARCHAR(128)` | `NULL` | — | 233/233 NULL |
| `district` | `VARCHAR(64)` | `NOT NULL` | — | Matches `hospitals.district` |
| `state` | `VARCHAR(64)` | `NOT NULL` | — | `'MADHYA PRADESH'` |
| `pin_code` | `VARCHAR(12)` | `NULL` | — | 233/233 NULL |
| `latitude` | `NUMERIC(9, 6)` | `NULL` | `CHECK (latitude IS NULL OR latitude BETWEEN -90 AND 90)` | 233/233 NULL |
| `longitude` | `NUMERIC(9, 6)` | `NULL` | `CHECK (longitude IS NULL OR longitude BETWEEN -180 AND 180)` | 233/233 NULL |
| `source_id` | `VARCHAR(32)` | `NOT NULL` | `REFERENCES sources(source_id)` | All `SRC_HOSP_MP` |

- **Indexes:** `idx_facility_locations_district_state` (`district`, `state`).

#### 4. `doctors`
| Column | PostgreSQL Type | Nullable | Constraints / Default | Notes |
| :--- | :--- | :---: | :--- | :--- |
| `doctor_id` | `VARCHAR(32)` | `NOT NULL` | `PRIMARY KEY` | ABDM HP-ID format |
| `hp_id` | `VARCHAR(32)` | `NOT NULL` | `UNIQUE` | Matches `doctor_id` |
| `registration_number` | `VARCHAR(48)` | `NOT NULL` | `UNIQUE` | Council registration ID |
| `doctor_name` | `VARCHAR(128)` | `NOT NULL` | — | Indexed with `gin_trgm_ops` |
| `doctor_category` | `VARCHAR(48)` | `NOT NULL` | — | 6 categories (Allopathic, Nurse, AYUSH, Pharmacist, Dentist) |
| `registering_council` | `VARCHAR(160)` | `NOT NULL` | — | 16 distinct councils |
| `registration_year` | `SMALLINT` | `NULL` | `CHECK (registration_year IS NULL OR registration_year BETWEEN 1940 AND 2030)` | 16/156 NULL |
| `source_note` | `TEXT` | `NULL` | — | 156/156 NULL |
| `source_id` | `VARCHAR(32)` | `NOT NULL` | `REFERENCES sources(source_id)` | All `SRC_DOC_ABDM` |

- **Indexes:** `idx_doctors_category` (`doctor_category`), `idx_doctors_council` (`registering_council`), `idx_doctors_name_trgm` `GIN (doctor_name gin_trgm_ops)`.

#### 5. `doctor_hospital_affiliations` *(Empty Schema Placeholder)*
| Column | PostgreSQL Type | Nullable | Constraints / Default | Notes |
| :--- | :--- | :---: | :--- | :--- |
| `affiliation_id` | `VARCHAR(48)` | `NOT NULL` | `PRIMARY KEY` | — |
| `doctor_id` | `VARCHAR(32)` | `NOT NULL` | `REFERENCES doctors(doctor_id) ON DELETE CASCADE` | — |
| `hospital_id` | `VARCHAR(32)` | `NOT NULL` | `REFERENCES hospitals(hospital_id) ON DELETE CASCADE` | — |
| `affiliation_source` | `VARCHAR(128)` | `NOT NULL` | — | — |
| `verification_status` | `VARCHAR(32)` | `NOT NULL` | — | — |
| `source_id` | `VARCHAR(32)` | `NOT NULL` | `REFERENCES sources(source_id)` | — |

- **Constraints & Indexes:** `UNIQUE (doctor_id, hospital_id)`, `idx_affiliations_hospital` (`hospital_id`). **0 rows ingested.**

#### 6. `accreditations` *(Empty Schema Placeholder)*
| Column | PostgreSQL Type | Nullable | Constraints / Default | Notes |
| :--- | :--- | :---: | :--- | :--- |
| `accreditation_id` | `VARCHAR(48)` | `NOT NULL` | `PRIMARY KEY` | — |
| `hospital_id` | `VARCHAR(32)` | `NOT NULL` | `REFERENCES hospitals(hospital_id) ON DELETE CASCADE` | — |
| `accreditation_type` | `VARCHAR(64)` | `NOT NULL` | — | e.g., NABH / NABL |
| `accreditation_number` | `VARCHAR(64)` | `NULL` | — | — |
| `valid_from` | `DATE` | `NULL` | — | — |
| `valid_to` | `DATE` | `NULL` | — | — |
| `source_id` | `VARCHAR(32)` | `NOT NULL` | `REFERENCES sources(source_id)` | — |
| `verification_status` | `VARCHAR(32)` | `NOT NULL` | — | — |

- **Indexes:** `idx_accreditations_hospital` (`hospital_id`). **0 rows ingested.**

#### 7. `medical_services`
| Column | PostgreSQL Type | Nullable | Constraints / Default | Notes |
| :--- | :--- | :---: | :--- | :--- |
| `service_id` | `VARCHAR(32)` | `NOT NULL` | `PRIMARY KEY` | `SVC_DIAG_0001`–`SVC_DIAG_0159` |
| `service_type` | `VARCHAR(32)` | `NOT NULL` | `CHECK (service_type IN ('Laboratory','Radiology'))` | 94 Lab, 65 Radiology |
| `category` | `VARCHAR(64)` | `NOT NULL` | — | 21 categories |
| `service_name` | `VARCHAR(128)` | `NOT NULL` | `UNIQUE` | 159 unique names |
| `patient_guide` | `TEXT` | `NOT NULL` | — | Plain-language summary |
| `source_id` | `VARCHAR(32)` | `NOT NULL` | `REFERENCES sources(source_id)` | All `SRC_DIAG_LIST` |

- **Indexes:** `idx_services_type_category` (`service_type`, `category`), `idx_services_name_trgm` `GIN (service_name gin_trgm_ops)`.

#### 8. `diagnostic_prices`
| Column | PostgreSQL Type | Nullable | Constraints / Default | Notes |
| :--- | :--- | :---: | :--- | :--- |
| `diagnostic_id` | `VARCHAR(32)` | `NOT NULL` | `PRIMARY KEY` | `DIAG_0001`–`DIAG_0159` |
| `service_id` | `VARCHAR(32)` | `NOT NULL` | `UNIQUE, REFERENCES medical_services(service_id) ON DELETE RESTRICT` | Strict 1:1 |
| `price` | `NUMERIC(10, 2)` | `NULL` | `CHECK (price IS NULL OR price > 0)` | Null on `DIAG_0042` |
| `currency` | `CHAR(3)` | `NOT NULL` | `DEFAULT 'INR'` | `'INR'` |
| `price_type` | `VARCHAR(48)` | `NOT NULL` | — | `'reference_standard_rate'` |
| `is_price_missing` | `BOOLEAN` | `NOT NULL` | `CHECK (is_price_missing = (price IS NULL))` | Enforces `NULL` consistency |
| `remarks` | `TEXT` | `NULL` | — | `Per film`, `Per test (each)`, etc. |
| `source_id` | `VARCHAR(32)` | `NOT NULL` | `REFERENCES sources(source_id)` | All `SRC_DIAG_LIST` |
| `effective_date` | `DATE` | `NULL` | — | 159/159 NULL |

- **Indexes:** `idx_diag_prices_price` (`price`) `WHERE price IS NOT NULL`.

#### 9. `procedure_prices`
| Column | PostgreSQL Type | Nullable | Constraints / Default | Notes |
| :--- | :--- | :---: | :--- | :--- |
| `procedure_id` | `VARCHAR(32)` | `NOT NULL` | `PRIMARY KEY` | `CGHS_0001`–`CGHS_1856` |
| `cghs_sr_no` | `INTEGER` | `NOT NULL` | `UNIQUE` | `1`–`1856` |
| `procedure_name` | `VARCHAR(255)` | `NOT NULL` | — | Non-unique (`Serum Iron` in 2 sections) |
| `section` | `VARCHAR(160)` | `NOT NULL` | — | 64 CGHS sections |
| `non_nabh_rate` | `NUMERIC(12, 2)` | `NULL` | `CHECK (non_nabh_rate IS NULL OR non_nabh_rate > 0)` | 28 NULLs |
| `nabh_rate` | `NUMERIC(12, 2)` | `NULL` | `CHECK (nabh_rate IS NULL OR nabh_rate > 0)` | 28 NULLs |
| `currency` | `CHAR(3)` | `NOT NULL` | `DEFAULT 'INR'` | `'INR'` |
| `remarks` | `TEXT` | `NULL` | — | Effective dates / deletion notes |
| `is_deleted_or_cross_ref` | `BOOLEAN` | `NOT NULL` | `DEFAULT FALSE`, `CHECK ((is_deleted_or_cross_ref = TRUE AND non_nabh_rate IS NULL AND nabh_rate IS NULL) OR is_deleted_or_cross_ref = FALSE)` | Enforces null rates on deleted/cross-ref rows |
| `reference_classification` | `VARCHAR(48)` | `NOT NULL` | — | `'cghs_reference_rate'` |
| `source_id` | `VARCHAR(32)` | `NOT NULL` | `REFERENCES sources(source_id)` | All `SRC_CGHS_BPL` |

- **Indexes:** `idx_proc_section` (`section`), `idx_proc_active` (`is_deleted_or_cross_ref`), `idx_proc_name_trgm` `GIN (procedure_name gin_trgm_ops)`.

#### 10. `medicine_prices`
| Column | PostgreSQL Type | Nullable | Constraints / Default | Notes |
| :--- | :--- | :---: | :--- | :--- |
| `drug_code` | `INTEGER` | `NOT NULL` | `PRIMARY KEY` | Range `1`–`9073` |
| `source_sr_no` | `INTEGER` | `NOT NULL` | `UNIQUE` | Range `1`–`2453` |
| `generic_name` | `VARCHAR(255)` | `NOT NULL` | — | Max len 200; non-unique across pack sizes |
| `unit_size` | `VARCHAR(128)` | `NOT NULL` | — | 375 unique pack/unit sizes |
| `mrp` | `NUMERIC(10, 2)` | `NOT NULL` | `CHECK (mrp >= 0)` | `0.00` on 353 rows |
| `currency` | `CHAR(3)` | `NOT NULL` | `DEFAULT 'INR'` | `'INR'` |
| `is_zero_mrp` | `BOOLEAN` | `NOT NULL` | `CHECK (is_zero_mrp = (mrp = 0))` | Enforces flag parity |
| `price_classification` | `VARCHAR(48)` | `NOT NULL` | — | `'pmbi_reference_mrp'` |
| `source_id` | `VARCHAR(32)` | `NOT NULL` | `REFERENCES sources(source_id)` | All `SRC_PMBI_MRP` |

- **Indexes:** `idx_med_zero_mrp` (`is_zero_mrp`), `idx_med_mrp` (`mrp`) `WHERE is_zero_mrp = FALSE`, `idx_med_name_trgm` `GIN (generic_name gin_trgm_ops)`.

#### 11. Application-Only Extension Tables *(Optional, Non-Dataset)*
Only if user-saved state is required via Supabase Auth:
- `saved_estimates` (`id UUID PK`, `user_id UUID NOT NULL`, `title VARCHAR(120)`, `payload JSONB NOT NULL`, `total_inr NUMERIC(12,2)`, `created_at TIMESTAMPTZ DEFAULT NOW()`).
- `saved_comparisons` (`id UUID PK`, `user_id UUID NOT NULL`, `hospital_ids TEXT[] NOT NULL`, `created_at TIMESTAMPTZ DEFAULT NOW()`).

---

## Task 5 — API Architecture Summary

A complete specification with request/response JSON schemas, filters, pagination, validation rules, and error payloads is provided in [API_CONTRACT_DRAFT.md](file:///D:/PROGRAMING%20FILE/Arogyaone/API_CONTRACT_DRAFT.md).

**Endpoint Groups (`/api/v1`):**
- `GET /health`, `GET /api/v1/meta/summary` — Liveness, DB connectivity, and live dataset counts.
- `GET /api/v1/facilities`, `GET /api/v1/facilities/{hospital_id}` — MP hospital discovery & detail with explicit null geo-fields.
- `GET /api/v1/professionals`, `GET /api/v1/professionals/{doctor_id}` — ABDM healthcare professional search (unlinked from hospitals).
- `GET /api/v1/services`, `GET /api/v1/services/{service_id}` — Lab & radiology catalog + `patient_guide`.
- `GET /api/v1/diagnostic-prices`, `GET /api/v1/diagnostic-prices/{diagnostic_id}` — Reference diagnostic rates.
- `GET /api/v1/procedure-prices`, `GET /api/v1/procedure-prices/{procedure_id}` — CGHS Bhopal reference rates (`nabh_rate` / `non_nabh_rate`).
- `GET /api/v1/medicines`, `GET /api/v1/medicines/{drug_code}` — PMBI generic medicines (`is_zero_mrp` flagged).
- `GET /api/v1/sources`, `GET /api/v1/sources/{source_id}` — Provenance registry.
- `POST /api/v1/cost-estimates` — Reference cost estimator separating priced sums from unpriced items.
- `POST /api/v1/comparisons/facilities` — Side-by-side comparison of 2–5 facilities.
- `POST /api/v1/navigation/symptoms` — Non-diagnostic symptom-to-specialty/service router.
- `POST /api/v1/assistant/query` — Grounded AI healthcare assistant with mandatory citations & guardrails.
- `GET/POST/DELETE /api/v1/me/saved-estimates` — Optional Supabase JWT-authenticated user workspace.

---

## Task 6 — Risks, Missing Data & Mitigations

| # | Missing / Limited Data | Affected Feature(s) | Blocks Backend? | Safe Alternative (Zero Fabrication) |
| :-: | :--- | :--- | :---: | :--- |
| 1 | **`doctor_hospital_affiliations.csv` is empty (0 rows)** | "Doctors at this hospital", "Where does Dr. X practice?" | **No** (Feature disabled) | Keep table empty; return `affiliations: []` and `affiliation_data_available: false`; keep doctor search standalone. |
| 2 | **`accreditations.csv` is empty (0 rows)** | NABH/NABL filter, hospital-specific NABH vs Non-NABH auto-tiering | **No** (Feature disabled) | Keep table empty; return `accreditations: []`; let users toggle `nabh` vs `non_nabh` manually in Cost Estimator. |
| 3 | **`facility_locations.csv` has 0/233 addresses, PINs, lat/lng** | Map view, radius search, distance sorting | **No** (Geo-radius blocked) | Support **district-level** filtering (`22` MP districts); expose `has_coordinates: false` and `null` coordinates. |
| 4 | **PMJAY specialty codes (`M1`, `S1`, `ER`, `SO`, etc.) lack a label dictionary CSV** | Human-readable specialty filter & symptom navigation | **Partial** (UX impact) | Store raw codes; optionally add an explicitly labeled `pmjay_code_reference` static dictionary sourced from official PMJAY HBP documentation (never guess unknown codes—display code as fallback). |
| 5 | **No hospital-specific procedure/diagnostic price lists** | Exact hospital-by-hospital price comparison | **No** | Frame Cost Estimator & Price Search strictly as **Reference Tariffs** (`CGHS Bhopal`, `PMBI MRP`, `Reference Standard Rate`) with explicit disclaimers. |
| 6 | **353 Zero-MRP medicines (`mrp = 0.0`)** | Medicine price sorting & cost estimation | **No** | Never display `₹0` or "Free"; expose `is_zero_mrp: true` + `mrp_status: "not_published"`, exclude from numeric totals, list in `unpriced_items`. |
| 7 | **1 missing diagnostic price (`DIAG_0042`) & 28 deleted/cross-ref CGHS rows** | Diagnostic & procedure cost math | **No** | Keep `price = NULL`; hide deleted/cross-ref CGHS rows by default (`include_deleted=false`); report unpriced items separately. |
| 8 | **Geographic & cohort skew** (MP-only hospitals, 90% Public PMJAY; only 41 Allopathic doctors among 156 ABDM professionals; Bhopal CGHS only) | Pan-India hospital search, specialist directory | **No** | Surface dataset coverage metadata via `/api/v1/meta/summary` (`state: MADHYA PRADESH`, `districts: 22`) so frontend sets accurate user expectations. |
| 9 | **All-null metadata columns** (`submitted_date`, `status_updated_date`, `doctors.source_note`, `diagnostic_prices.effective_date`, `sources.original_url`) | Timeline/freshness badges | **No** | Keep columns nullable in Postgres and omit or return `null` cleanly; rely on `sources.collection_date` / `sources.effective_date` where present. |
| 10 | **Duplicate `(generic_name, unit_size)` (`drug_code` 1738 & 2040) & 12 shared CHC phone numbers** | Uniqueness assumptions during ingestion | **No** | Key medicines strictly by `drug_code` (PK) and hospitals by `hospital_id` (PK); never place `UNIQUE` on `hospital_contact` or `(generic_name, unit_size)`. |

---

## Task 7 — Phase-by-Phase Backend Implementation Roadmap

Target: **90–95% complete, production-deployed backend** ready for frontend integration within a hackathon sprint.

| Phase | Scope & Deliverables | Key Technical Tasks | Est. Effort |
| :---: | :--- | :--- | :---: |
| **1. Foundation** | Project skeleton & config | Initialize `app/` modular structure (`core`, `db`, `modules/*`), `pyproject.toml`/`requirements.txt`, `pydantic-settings` `.env` schema, `/health` endpoint, CORS & error handlers. | 0.5 day |
| **2. Database Schema** | Supabase PostgreSQL + Alembic | Provision Supabase project, enable `pg_trgm`, author SQLAlchemy 2.0 models for all 10 CSV tables (+ optional `saved_estimates`), generate & run initial Alembic migration. | 0.5 day |
| **3. CSV Ingestion** | Idempotent ETL loader | Write Python script reading directly from `Arogyaone_Final_Dataset.zip` (preserving `NULL`s, `is_zero_mrp`, `is_deleted_or_cross_ref`, `current_specialty_codes` array, `0` rows for empty tables) using bulk `UPSERT` (`ON CONFLICT DO UPDATE`). Verify exact row counts match audit. | 0.5 day |
| **4. Core Catalog APIs** | Read & Source endpoints | Implement `/sources`, `/facilities`, `/professionals`, `/services`, `/diagnostic-prices`, `/procedure-prices`, `/medicines`, and `/meta/summary` with pagination. | 1 day |
| **5. Search & Filtering** | Fuzzy & multi-facet queries | Add `pg_trgm` search (`q`), GIN array containment (`specialty_code`), tier/price range filters, and query latency checks (`<100ms`). | 0.5 day |
| **6. Cost Estimation** | Reference calculator | Implement `POST /api/v1/cost-estimates` with NABH/Non-NABH rate toggling, quantity math, zero-MRP/null isolation into `unpriced_items`, and unit tests for edge cases (`DIAG_0042`, `CGHS_0384`, `drug_code=701`). | 0.5 day |
| **7. Comparison & Symptom Nav** | Comparison + Non-diagnostic router | Implement `POST /api/v1/comparisons/facilities` (2–5 hospitals, specialty overlap matrix) and `POST /api/v1/navigation/symptoms` (curated rule map + district hospital lookup). | 0.5 day |
| **8. AI Assistant & Auth** | Grounded LLM + Supabase JWT | Implement `POST /api/v1/assistant/query` (DB-tool retrieval + citation verification + guardrail prompt) and optional Supabase JWT verification for `/api/v1/me/*`. | 0.5–1 day |
| **9. Testing & Render Deploy** | QA & Go-Live | Run `pytest` suite (contract, null-safety, zero-MRP, no-false-link assertions), configure `render.yaml` / `Procfile`, deploy to Render, verify `/docs` & `/health` for frontend handoff. | 0.5 day |

**Recommended Directory Layout (for Phase 1):**
```text
Arogyaone/
├── Dataset/
│   └── Arogyaone_Final_Dataset.zip
├── backend/
│   ├── alembic/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/          # config, database, auth, exceptions, logging
│   │   ├── models/        # SQLAlchemy 2.0 ORM models
│   │   ├── schemas/       # Pydantic v2 request/response DTOs
│   │   ├── modules/       # facilities, professionals, services, pricing, estimator, comparison, navigation, assistant, sources
│   │   └── scripts/       # ingest_dataset.py
│   ├── tests/
│   ├── alembic.ini
│   ├── requirements.txt
│   └── render.yaml
├── AROGYAONE_PREBUILD_BACKEND_AUDIT.md
└── API_CONTRACT_DRAFT.md
```
