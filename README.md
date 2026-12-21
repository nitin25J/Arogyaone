# 🩺 Arogyaone

### Explore healthcare. Understand reference costs. Make informed choices.

**Arogyaone** is a source-aware healthcare discovery and reference-cost transparency platform, initially focused on Madhya Pradesh.

It brings together healthcare facility records, professional registry information, diagnostic service references, CGHS procedure tariffs and PMBI medicine reference prices through a unified platform backed by a structured REST API and a database-grounded AI assistant.

The platform is designed to make healthcare information easier to explore, compare and understand while preserving the original context and limitations of every data source.

---
## 02. What is Arogyaone?

Healthcare information is often fragmented across facility directories, professional registries, diagnostic catalogues, procedure tariffs and medicine price lists. Understanding these sources independently can make it difficult to explore healthcare information and interpret associated costs.

**Arogyaone** brings these distinct information sources together into a unified healthcare discovery and reference-cost transparency platform.

Built with a database-first architecture, Arogyaone combines structured healthcare datasets, advanced PostgreSQL search, evidence-based facility comparison and a database-grounded AI assistant to help users explore healthcare information through a single interface.

Initially focused on **Madhya Pradesh, India**, the platform provides a structured foundation for expanding healthcare information coverage while maintaining source traceability and data integrity.

### Core Capabilities

| Capability | Description |
|---|---|
| **Healthcare Facility Discovery** | Explore and filter registered healthcare facilities using available district, facility type, empanelment and other verified attributes. |
| **Healthcare Professional Directory** | Search registered healthcare professionals using names, registration identifiers, councils and available professional categories. |
| **Diagnostic Price Explorer** | Browse laboratory and radiology service catalogues alongside their published reference-price information. |
| **Procedure Tariff Explorer** | Explore CGHS Bhopal procedure tariffs, including separate NABH and non-NABH reference rates. |
| **Medicine Price Explorer** | Search generic medicines and inspect PMBI source-listed maximum retail price information. |
| **Advanced Search Engine** | Perform exact, partial, prefix and typo-tolerant searches using PostgreSQL trigram indexing and relevance-based ranking. |
| **Reference Cost Estimation** | Generate itemized reference-cost estimates using database records, decimal arithmetic and separately classified pricing categories. |
| **Facility Comparison** | Compare two to five healthcare facilities using available verified attributes without inventing hospital rankings or quality scores. |
| **AI Healthcare Assistant** | Interact with a database-grounded assistant powered by Gemini Helium with automatic Gemini Flash-Lite fallback and controlled read-only retrieval tools. |
| **Source and Data Transparency** | Inspect source metadata, pricing classifications and provenance associated with healthcare records. |

### Design Principles

**1. Database-Driven Information**

- Healthcare information is retrieved from structured PostgreSQL records and verified sources rather than generated from hardcoded healthcare entries.
- Missing information remains explicitly unavailable instead of being replaced with assumed values.

**2. Reference-Cost Transparency**

- Diagnostic reference prices, CGHS procedure tariffs and PMBI medicine MRPs remain separate pricing categories.
- Reference rates are never presented as actual hospital quotations or guaranteed patient-payable amounts.

**3. Evidence-Based Intelligence**

- The AI assistant retrieves information through controlled backend services.
- Responses are grounded in available database records, with missing information and source limitations explicitly acknowledged.

**4. Data Integrity and Clinical Safety**

- Missing prices remain `NULL` rather than becoming zero.
- Unpublished medicine MRPs are not interpreted as free medicines.
- Unverified hospital affiliations, locations, accreditations and service availability are not fabricated.
- Clinical recommendations and emergency classification remain disabled until verified evidence and the required clinical approvals are available.

### What Makes Arogyaone Different?

Arogyaone prioritizes the reliability and traceability of healthcare information over artificial completeness.

Every supported result is intended to retain its original data context, pricing classification and source provenance. Where the underlying information is incomplete or unavailable, the platform communicates that limitation rather than presenting an unsupported claim.


## 03. System Architecture

Arogyaone follows a modular, layered architecture connecting the frontend application, backend services, centralized database and AI provider into a unified healthcare information platform.

### High-Level System Architecture

```mermaid
flowchart TB

    USER(["USER"])

    subgraph FRONTEND["FRONTEND LAYER"]
        direction TB
        UI["React + TypeScript + Vite"]
        CLIENT["Frontend API Client"]
        UI --> CLIENT
    end

    subgraph BACKEND["BACKEND LAYER — FASTAPI"]
        direction TB
        API["REST API & Request Processing"]
        SERVICES["Healthcare Service Layer"]
        AI["AI Assistant Orchestrator"]
        
        API --> SERVICES
        API --> AI
        AI --> SERVICES
    end

    subgraph AI_PROVIDER["AI PROVIDER LAYER"]
        direction LR
        HELIUM["Gemini Helium<br/>Primary Model"]
        FLASH["Gemini Flash-Lite<br/>Fallback Model"]
        HELIUM -.->|"Model-specific quota exhausted"| FLASH
    end

    subgraph DATABASE["DATA LAYER — SUPABASE POSTGRESQL"]
        direction TB
        ORM["SQLAlchemy + psycopg"]
        DB[("PostgreSQL Database")]
        ORM --> DB
    end

    subgraph INGESTION["DATA INGESTION PIPELINE"]
        direction LR
        DATASET["Healthcare Dataset<br/>ZIP / CSV"]
        VALIDATION["Validation &<br/>Normalization"]
        DATASET --> VALIDATION
    end

    USER --> UI
    CLIENT <-->|HTTPS / JSON| API

    SERVICES <--> ORM

    AI <-->|AI Requests & Responses| HELIUM
    AI <-->|Fallback Requests & Responses| FLASH

    VALIDATION --> DB

    classDef user fill:#0B1735,stroke:#60A5FA,color:#EAF4FF,stroke-width:2px;
    classDef frontend fill:#12345B,stroke:#55A9F5,color:#F0F7FF,stroke-width:1.8px;
    classDef backend fill:#142E59,stroke:#5797EA,color:#F0F5FF,stroke-width:2px;
    classDef service fill:#153D54,stroke:#36B8B0,color:#E5FFFC,stroke-width:1.8px;
    classDef ai fill:#263954,stroke:#8DB7E8,color:#F1F6FF,stroke-width:1.8px;
    classDef database fill:#103C57,stroke:#43C8C0,color:#E8FFFC,stroke-width:2px;
    classDef ingestion fill:#3B3451,stroke:#B5A2E8,color:#F7F1FF,stroke-width:1.8px;

    class USER user;
    class UI,CLIENT frontend;
    class API backend;
    class SERVICES,AI service;
    class HELIUM,FLASH ai;
    class ORM,DB database;
    class DATASET,VALIDATION ingestion;
```


# 04. Frontend Architecture

The Arogyaone frontend is built using **React 19, TypeScript and Vite**. It follows a component-based architecture with centralized navigation, shared application state, reusable UI components and a structured API communication layer.

The frontend acts as the presentation layer of Arogyaone, allowing users to access healthcare discovery, facility comparison, reference-cost estimation and AI-assisted information through a unified interface.

## 4.1 Frontend Architecture Diagram

```mermaid
flowchart TB

    USER(["USER / BROWSER"])

    subgraph FRONTEND["FRONTEND APPLICATION — REACT + VITE"]
        direction TB

        ENTRY["Application Entry Point<br/>main.tsx"]

        APP["App.tsx<br/>BrowserRouter + Route Management"]

        SHELL["Application Shell<br/>Sidebar • Topbar • Mobile Navigation"]

        subgraph PAGES["APPLICATION PAGES"]
            direction LR

            DASH["Dashboard"]
            FIND["Healthcare<br/>Discovery"]
            COMPARE["Facility<br/>Comparison"]
            EST["Cost<br/>Estimator"]
            ASSIST["AI Assistant"]
            OTHER["Budget • Plans<br/>Reports • Profile"]
        end

        subgraph SHARED["SHARED FRONTEND MODULES"]
            direction LR
            CONTEXT["WorkspaceContext<br/>Shared Application State"]
            COMPONENTS["Reusable UI<br/>Components"]
            TYPES["TypeScript API<br/>Types"]
        end

        API["Centralized API Client<br/>services/api.ts"]

        ENTRY --> APP
        APP --> SHELL
        SHELL --> PAGES

        PAGES --> CONTEXT
        PAGES --> COMPONENTS
        PAGES --> API
        API <--> TYPES
    end

    USER --> ENTRY

    subgraph BROWSER["BROWSER STORAGE"]
        direction LR
        SESSION[("sessionStorage")]
        MEMORY["In-Memory State"]
    end

    CONTEXT <-->|Session-scoped state| SESSION
    CONTEXT <-->|Transient interface state| MEMORY

    subgraph BACKEND["BACKEND APPLICATION"]
        FASTAPI["Arogyaone REST API<br/>FastAPI"]
    end

    API <-->|HTTPS / JSON| FASTAPI

    classDef user fill:#0B1735,stroke:#60A5FA,color:#EAF4FF,stroke-width:2px;
    classDef frontend fill:#12345B,stroke:#55A9F5,color:#F0F7FF,stroke-width:1.8px;
    classDef page fill:#17466B,stroke:#46B6DE,color:#F3FAFF,stroke-width:1.5px;
    classDef shared fill:#13504E,stroke:#38C6B5,color:#E8FFFB,stroke-width:1.5px;
    classDef session fill:#263954,stroke:#8DB7E8,color:#F1F6FF,stroke-width:1.5px;
    classDef backend fill:#142E59,stroke:#5797EA,color:#F0F5FF,stroke-width:2px;

    class USER user;
    class ENTRY,APP,SHELL,API frontend;
    class DASH,FIND,COMPARE,EST,ASSIST,OTHER page;
    class CONTEXT,COMPONENTS,TYPES shared;
    class SESSION,MEMORY session;
    class FASTAPI backend;
```

## 4.2 Frontend Technology Stack

| Technology | Purpose |
|---|---|
| **React 19** | Component-based user interface development |
| **TypeScript 5.8** | Static typing and application-level type safety |
| **Vite** | Development server and frontend build tooling |
| **React Router 7** | Client-side navigation and route management |
| **Tailwind CSS 4** | Utility-first styling |
| **Lucide React** | Interface icons |
| **Fetch API** | HTTP communication with backend services |
| **Browser sessionStorage** | Session-scoped application preferences and selections |

## 4.3 Application Pages and Modules

The frontend currently defines nine primary application routes.

| Route | Module | Responsibility |
|---|---|---|
| `/` | Dashboard | Healthcare platform overview and source information |
| `/find` | Healthcare Discovery | Search facilities, professionals, diagnostics, procedures and medicines |
| `/compare` | Facility Comparison | Compare selected healthcare facilities |
| `/estimator` | Cost Estimator | Generate itemized reference-cost estimates |
| `/budget` | Budget Planner | Organize user-entered expected expenses |
| `/plans` | Care Plans | Maintain a browser-session checklist |
| `/reports` | Medical Reports | Local document-selection preview |
| `/assistant` | AI Assistant | Interact with the database-grounded AI assistant |
| `/profile` | Preferences & Privacy | Manage browser-session preferences |

## 4.4 Frontend-to-Backend Communication

A centralized API client handles communication between the React application and FastAPI backend.

**Implementation:**

`frontend/src/services/api.ts`

Its responsibilities include:

- Centralized backend base URL configuration through `VITE_API_BASE_URL`.
- HTTP request execution using the Fetch API.
- Query parameter construction and serialization.
- Request and response handling.
- Standardized API error parsing.
- Request ID and retry information extraction.

API contracts and TypeScript definitions are maintained in:

`frontend/src/types/api.ts`

**Communication Flow:**

```text
React Page
    |
    v
Centralized API Client
    |
    v
FastAPI REST Endpoint
    |
    v
Service Layer
    |
    v
JSON Response
    |
    v
React UI Update
```

## 4.5 Shared State Management

A centralized React Context provider manages shared frontend application state.

**Implementation:**

`frontend/src/context/WorkspaceContext.tsx`

Responsibilities include:

- Backend health and metadata.
- Facility comparison selections.
- Cost estimator cart items.
- Guest profile preferences.
- Planned expenses.
- Care plan items.
- Assistant chat history.
- Toast notifications.

The application uses browser `sessionStorage` for selected session-scoped workspace information, while transient interface state remains in React memory.

## 4.6 Reusable UI Architecture

The frontend separates layout components from reusable interface components.

**Layout Components**

- `AppShell`
- `Sidebar`
- `Topbar`
- `MobileNav`

**Reusable UI Components**

- `Badge`
- `EmptyState`
- `ErrorBanner`
- `Modal`
- `PageHeader`
- `Pagination`
- `Skeleton`
- `ToastContainer`

This component structure promotes consistency, maintainability and reuse across application pages.

## 4.7 Frontend Data Handling

The current implementation distinguishes between live backend functionality and browser-only workspace features.

| Functionality | Data Handling |
|---|---|
| Healthcare Discovery | Live FastAPI and PostgreSQL |
| Facility Comparison | Live FastAPI and PostgreSQL |
| Reference-Cost Estimation | Live FastAPI and PostgreSQL |
| AI Assistant | FastAPI, Gemini and database-grounded retrieval |
| Dashboard Metadata | Live backend APIs |
| Budget Planner | Browser session state |
| Care Plans | Browser session state |
| Profile Preferences | Browser session state |
| Medical Reports | Local document-selection preview |

The medical reports module currently provides a local file-selection preview; it does not perform document uploads, storage or OCR processing.

Budget, care-plan and profile information currently uses browser-side state rather than persistent server-side user accounts.

The frontend and backend are designed to communicate through documented REST API contracts, allowing the frontend interface to evolve independently of backend business logic.




## 05. Backend Architecture

Arogyaone uses a modular backend architecture built with **Python and FastAPI**. The backend separates API request handling, validation, business logic, database operations and AI orchestration into dedicated modules.

This architecture promotes maintainability, controlled data access, reusable business logic and independent development of healthcare services.

### 5.1 Backend Architecture Diagram

```mermaid
flowchart TB

    CLIENT(["FRONTEND / API CLIENT"])

    subgraph APP["APPLICATION ENTRY LAYER"]
        direction TB
        MAIN["main.py<br/>FastAPI Application"]
        CORE["Core Infrastructure<br/>Configuration • Logging<br/>Middleware • Exception Handling"]
        ROUTER["Versioned API Router<br/>/api/v1/*"]

        MAIN --> CORE --> ROUTER
    end

    CLIENT --> MAIN

    subgraph API["API LAYER — ENDPOINT ROUTERS"]
        direction TB

        subgraph ROUTES["DOMAIN ENDPOINTS"]
            direction LR
            FAC["Facilities"]
            PRO["Professionals"]
            PRICE["Healthcare Pricing"]
            SEARCH["Search & Suggestions"]
            COST["Cost & Comparison"]
            AI["AI Assistant"]
            NAV["Clinical Navigation"]
        end
    end

    ROUTER --> ROUTES

    subgraph SCHEMA["VALIDATION LAYER — PYDANTIC"]
        direction LR
        REQUEST["Request Schemas"]
        RESPONSE["Response Schemas"]
    end

    ROUTES --> REQUEST

    subgraph SERVICE["BUSINESS LOGIC LAYER"]
        direction TB

        subgraph DOMAIN["HEALTHCARE SERVICES"]
            direction LR
            S1["Facility &<br/>Professional Services"]
            S2["Service &<br/>Pricing Services"]
            S3["Search Engine<br/>& Suggestions"]
            S4["Cost Estimation<br/>& Comparison"]
            S5["Source &<br/>Provenance"]
        end

        subgraph AI_LAYER["AI ORCHESTRATION"]
            direction LR
            ASSIST["Assistant Service"]
            TOOLS["Read-Only<br/>Retrieval Dispatcher"]
            PROVIDER["Gemini Provider<br/>Adapter"]
        end

        subgraph GOVERNANCE["CLINICAL GOVERNANCE"]
            direction LR
            NAVS["Navigation Service"]
            GOV["Clinical Governance<br/>Service"]
        end

    end

    REQUEST --> DOMAIN
    REQUEST --> AI_LAYER

    FAC --> S1
    PRO --> S1
    PRICE --> S2
    SEARCH --> S3
    COST --> S4
    AI --> ASSIST
    NAV --> NAVS

    ASSIST --> TOOLS
    ASSIST <--> PROVIDER

    TOOLS --> S1
    TOOLS --> S2
    TOOLS --> S3
    TOOLS --> S4
    TOOLS --> S5

    DOMAIN --> RESPONSE
    AI_LAYER --> RESPONSE

    subgraph DATABASE["DATABASE ACCESS LAYER"]
        direction TB
        DEP["Database Dependencies<br/>get_db()"]
        SESSION["SQLAlchemy Session<br/>& Engine"]
        DRIVER["psycopg v3"]
        DB[("SUPABASE<br/>POSTGRESQL 17")]

        DEP --> SESSION --> DRIVER --> DB
    end

    DOMAIN --> DEP
    NAVS --> DEP
    GOV --> DEP

    subgraph EXTERNAL_AI["GOOGLE GEMINI PROVIDERS"]
        direction LR
        HELIUM["Gemini Helium<br/>Primary"]
        FLASH["Gemini 3.5 Flash-Lite<br/>Fallback"]
        HELIUM -.->|"Eligible model-specific<br/>quota exhaustion"| FLASH
    end

    PROVIDER <-->|Generation & Tool Calls| HELIUM
    PROVIDER <-->|Fallback Requests| FLASH

    classDef client fill:#0B1735,stroke:#60A5FA,color:#EAF4FF,stroke-width:2px;
    classDef app fill:#142E59,stroke:#5797EA,color:#F0F5FF,stroke-width:2px;
    classDef core fill:#1A3F70,stroke:#62A5F5,color:#F2F7FF,stroke-width:1.5px;
    classDef api fill:#17466B,stroke:#46B6DE,color:#F3FAFF,stroke-width:1.5px;
    classDef schema fill:#29394D,stroke:#8DB7E8,color:#EDF5FF,stroke-width:1.5px;
    classDef service fill:#153D54,stroke:#36B8B0,color:#E5FFFC,stroke-width:1.5px;
    classDef ai fill:#263954,stroke:#8DB7E8,color:#F1F6FF,stroke-width:1.8px;
    classDef clinical fill:#29394D,stroke:#8799AB,color:#E8EEF5,stroke-dasharray:5 4;
    classDef database fill:#103C57,stroke:#43C8C0,color:#E8FFFC,stroke-width:2px;

    class CLIENT client;
    class MAIN,ROUTER app;
    class CORE core;
    class FAC,PRO,PRICE,SEARCH,COST,AI,NAV api;
    class REQUEST,RESPONSE schema;
    class S1,S2,S3,S4,S5 service;
    class ASSIST,TOOLS,PROVIDER,HELIUM,FLASH ai;
    class NAVS,GOV clinical;
    class DEP,SESSION,DRIVER,DB database;
```

### 5.2 Backend Technology Stack

| Technology | Responsibility |
|---|---|
| **Python 3.13** | Backend programming language |
| **FastAPI** | REST API development and request processing |
| **Pydantic v2** | Request validation and response serialization |
| **SQLAlchemy 2.x** | ORM and database session management |
| **psycopg v3** | PostgreSQL connectivity |
| **Supabase PostgreSQL** | Central relational database |
| **Alembic** | Database schema migrations |
| **Google Gen AI SDK** | Gemini integration and function calling |
| **Pytest** | Automated testing |

### 5.3 Application Core

**Location:** `backend/app/`

The application entry point is `main.py`, which initializes the FastAPI application and registers the required routers and middleware.

Core infrastructure is organized under `app/core/`.

| Module | Responsibility |
|---|---|
| `config.py` | Centralized environment-based configuration |
| `exceptions.py` | Standardized API exception handling |
| `logging.py` | Structured logging and request identification |
| `rate_limit.py` | Request-rate limiting |

The application uses middleware for CORS, request identification, logging and error handling.

### 5.4 API Routing Layer

**Location:** `backend/app/api/v1/`

All versioned API endpoints are registered through a centralized router.

The endpoint modules are organized by functionality:

| Endpoint | Responsibility |
|---|---|
| `facilities.py` | Facility discovery, filtering and details |
| `professionals.py` | Healthcare professional search |
| `services.py` | Medical service catalogue |
| `diagnostic_prices.py` | Diagnostic reference prices |
| `procedure_prices.py` | CGHS procedure tariffs |
| `medicines.py` | Medicine catalogue and MRP information |
| `sources.py` | Source and provenance information |
| `metadata.py` | Dynamic database summary |
| `search.py` | Advanced search suggestions |
| `cost_estimates.py` | Reference-cost estimation |
| `comparisons.py` | Facility comparison |
| `assistant.py` | AI assistant API |
| `navigation.py` | Gated clinical navigation |

Health endpoints are maintained separately within the API structure.

### 5.5 Schema and Validation Layer

**Location:** `backend/app/schemas/`

Pydantic schemas define the data contracts between API requests, business services and API responses.

Their responsibilities include:

- Request field validation.
- Data-type enforcement.
- Input constraints.
- Response serialization.
- Pagination structures.
- Nullable and unavailable-value handling.
- Consistent API response formats.

### 5.6 Business Logic — Service Layer

**Location:** `backend/app/services/`

The service layer contains the core healthcare operations independently of HTTP request handling.

| Service Module | Responsibility |
|---|---|
| `facilities_service.py` | Facility queries and filtering |
| `professionals_service.py` | Professional retrieval |
| `services_service.py` | Medical service operations |
| `diagnostic_prices_service.py` | Diagnostic pricing retrieval |
| `procedure_prices_service.py` | Procedure tariff retrieval |
| `medicines_service.py` | Medicine information and MRPs |
| `search_engine.py` | Matching, similarity and relevance ranking |
| `suggestions_service.py` | Database-backed search suggestions |
| `cost_estimation_service.py` | Reference-cost calculations |
| `comparison_service.py` | Facility comparison |
| `sources_service.py` | Source metadata and provenance |
| `metadata_service.py` | Dynamic database statistics |
| `dataset_ingestion.py` | Dataset validation and ingestion |

### 5.7 Database Access Layer

**Location:** `backend/app/db/`

The database access layer centralizes PostgreSQL connectivity and session management.

| Module | Responsibility |
|---|---|
| `base.py` | SQLAlchemy declarative base |
| `session.py` | Database engine and session factory |
| `dependencies.py` | FastAPI database session dependency |

**Database request lifecycle:**

1. The API endpoint receives a validated request.
2. The database dependency provides a SQLAlchemy session.
3. The appropriate service executes parameterized queries.
4. SQLAlchemy communicates with PostgreSQL through psycopg v3.
5. Retrieved records are transformed through response schemas.
6. The session is closed after request processing.

Alembic manages database schema evolution and migration history.

### 5.8 AI Assistant Orchestration

The AI subsystem separates natural-language processing, database retrieval and external model communication.

| Module | Responsibility |
|---|---|
| `assistant_service.py` | Assistant request orchestration and response generation |
| `assistant_retrieval.py` | Validation and execution of read-only retrieval tools |
| `ai_provider.py` | Gemini model communication and provider configuration |

The assistant uses nine allow-listed retrieval operations that reuse the existing healthcare service layer.

**Model configuration:**

- Primary: `gemini-helium`
- Fallback: `gemini-3.5-flash-lite`

When a confirmed model-specific quota exhaustion occurs, the backend can attempt the fallback model once while preserving completed retrieval results.

Neither model receives unrestricted SQL execution or database-write permissions.

### 5.9 Clinical Governance

Clinical governance is maintained separately from the active healthcare discovery and pricing services.

It includes:

- Clinical source management.
- Canonical specialty definitions.
- Symptom concepts.
- Symptom-to-specialty mapping infrastructure.
- Emergency rule infrastructure.
- Clinical review and approval records.
- Facility specialty-code mapping.

Clinical navigation remains fail-closed until the required clinical evidence and approval conditions are satisfied.

### 5.10 Request Processing Lifecycle

A typical backend request follows this sequence:

1. FastAPI receives an HTTP request.
2. Application middleware processes request identification, logging, CORS and rate limiting.
3. The API router directs the request to the appropriate endpoint.
4. Pydantic validates the incoming request.
5. The service layer performs the required business operations.
6. SQLAlchemy retrieves the necessary PostgreSQL records.
7. The response is validated and serialized.
8. FastAPI returns structured JSON to the frontend.

This modular architecture keeps API routing, validation, healthcare business logic, data access and AI orchestration separated while allowing them to function as one integrated backend.



## 06. Database Architecture

Arogyaone uses **Supabase PostgreSQL 17** as its centralized relational database. The database follows a structured, normalized design that organizes healthcare facility records, professional registries, diagnostic catalogues, procedure tariffs, medicine prices and source metadata into relational entities.

The database architecture consists of **17 application tables**, divided into two primary domains:

- **Healthcare Data Domain:** 10 tables containing imported healthcare records and reference information.
- **Clinical Governance Domain:** 7 tables providing infrastructure for evidence-backed specialties, symptom concepts, clinical mappings, emergency rules and review history.

Database operations are managed using SQLAlchemy 2.x with psycopg v3, while Alembic maintains database schema versions and migrations.

### 6.1 Database Technology Stack

| Technology | Responsibility |
|---|---|
| **Supabase PostgreSQL 17** | Central relational database |
| **SQLAlchemy 2.x** | ORM and relational data access |
| **psycopg v3** | PostgreSQL connectivity |
| **Alembic** | Schema migrations and version management |
| **PostgreSQL pg_trgm** | Trigram-based similarity search |
| **GIN Indexes** | Accelerated fuzzy text-search operations |

### 6.2 Healthcare Data Entity Relationship Diagram

The healthcare data domain contains 10 relational tables. Source metadata provides provenance for imported records, while dedicated relationships connect facilities, geographic metadata, professionals, services and their corresponding reference-price records.

```mermaid
%%{init: {'theme':'base','themeVariables':{'primaryColor':'#12345B','primaryTextColor':'#F0F7FF','primaryBorderColor':'#55A9F5','lineColor':'#46B6DE','secondaryColor':'#153D54','tertiaryColor':'#103C57','fontFamily':'Arial'}}}%%
erDiagram

    SOURCES {
        string source_id PK
        string source_name
        string original_url
        date collection_date
        date effective_date
        string source_type
        string pricing_scope
    }

    HOSPITALS {
        string hospital_id PK
        int source_serial_no
        string hospital_name
        string district
        string state
        string hospital_type
        string empanelment_type
        string source_id FK
    }

    FACILITY_LOCATIONS {
        string hospital_id PK, FK
        string address
        string locality
        string district
        string state
        string pin_code
        decimal latitude
        decimal longitude
        string source_id FK
    }

    DOCTORS {
        string doctor_id PK
        string hp_id
        string registration_number
        string doctor_name
        string doctor_category
        string registering_council
        int registration_year
        string source_id FK
    }

    DOCTOR_HOSPITAL_AFFILIATIONS {
        string affiliation_id PK
        string doctor_id FK
        string hospital_id FK
        string affiliation_source
        string verification_status
        string source_id FK
    }

    ACCREDITATIONS {
        string accreditation_id PK
        string hospital_id FK
        string accreditation_type
        string accreditation_number
        date valid_from
        date valid_to
        string source_id FK
    }

    MEDICAL_SERVICES {
        string service_id PK
        string service_type
        string category
        string service_name
        string patient_guide
        string source_id FK
    }

    DIAGNOSTIC_PRICES {
        string diagnostic_id PK
        string service_id FK
        decimal price
        string currency
        string price_type
        boolean is_price_missing
        string source_id FK
    }

    PROCEDURE_PRICES {
        string procedure_id PK
        int cghs_sr_no
        string procedure_name
        string section
        decimal non_nabh_rate
        decimal nabh_rate
        boolean is_deleted_or_cross_ref
        string source_id FK
    }

    MEDICINE_PRICES {
        int drug_code PK
        int source_sr_no
        string generic_name
        string unit_size
        decimal mrp
        string currency
        boolean is_zero_mrp
        string source_id FK
    }

    SOURCES ||--o{ HOSPITALS : documents
    SOURCES ||--o{ FACILITY_LOCATIONS : documents
    SOURCES ||--o{ DOCTORS : documents
    SOURCES ||--o{ DOCTOR_HOSPITAL_AFFILIATIONS : documents
    SOURCES ||--o{ ACCREDITATIONS : documents
    SOURCES ||--o{ MEDICAL_SERVICES : documents
    SOURCES ||--o{ DIAGNOSTIC_PRICES : documents
    SOURCES ||--o{ PROCEDURE_PRICES : documents
    SOURCES ||--o{ MEDICINE_PRICES : documents

    HOSPITALS ||--o| FACILITY_LOCATIONS : has
    HOSPITALS ||--o{ DOCTOR_HOSPITAL_AFFILIATIONS : associated_through
    DOCTORS ||--o{ DOCTOR_HOSPITAL_AFFILIATIONS : associated_through
    HOSPITALS ||--o{ ACCREDITATIONS : has_verified_records

    MEDICAL_SERVICES ||--o| DIAGNOSTIC_PRICES : has_reference_price

    classDef master fill:#12345B,stroke:#55A9F5,color:#F0F7FF,stroke-width:2px;
    classDef healthcare fill:#153D54,stroke:#36B8B0,color:#E5FFFC,stroke-width:1.5px;
    classDef pricing fill:#17466B,stroke:#46B6DE,color:#F3FAFF,stroke-width:1.5px;

    class SOURCES master;
    class HOSPITALS,FACILITY_LOCATIONS,DOCTORS,DOCTOR_HOSPITAL_AFFILIATIONS,ACCREDITATIONS,MEDICAL_SERVICES healthcare;
    class DIAGNOSTIC_PRICES,PROCEDURE_PRICES,MEDICINE_PRICES pricing;
```

### 6.3 Clinical Governance Entity Relationship Diagram

The clinical governance domain is designed to support evidence-backed clinical information through source traceability, controlled lifecycle states and review requirements.

These tables provide infrastructure for future clinical functionality. Their existence does not mean that symptom-based recommendations or emergency classification are currently enabled.

```mermaid
%%{init: {'theme':'base','themeVariables':{'primaryColor':'#263954','primaryTextColor':'#F1F6FF','primaryBorderColor':'#8DB7E8','lineColor':'#46B6DE','secondaryColor':'#153D54','tertiaryColor':'#29394D','fontFamily':'Arial'}}}%%
erDiagram

    CLINICAL_SOURCES {
        string clinical_source_id PK
        string source_title
        string issuing_organization
        string source_url
        date publication_date
        date revision_date
        string geographic_applicability
        string license_type
        string reuse_permission_status
        string source_verification_status
    }

    CANONICAL_SPECIALTIES {
        string specialty_id PK
        string canonical_name
        string authoritative_source_id FK
        string authoritative_source_reference
        string specialty_status
    }

    SYMPTOM_CONCEPTS {
        string symptom_id PK
        string canonical_term
        string description
        string terminology_system
        string terminology_code
        string source_id FK
        string verification_status
    }

    SYMPTOM_SPECIALTY_MAPPINGS {
        string mapping_id PK
        string symptom_id FK
        string specialty_id FK
        string source_id FK
        string source_document_version
        string evidence_reference
        string evidence_reuse_status
        string clinical_review_status
        string approval_status
        int mapping_version
    }

    EMERGENCY_RED_FLAG_RULES {
        string rule_id PK
        string rule_identifier
        string rule_description
        string source_id FK
        string source_document_version
        string evidence_locator
        string clinical_review_status
        string approval_status
    }

    CLINICAL_REVIEW_AUDIT_LOG {
        string review_id PK
        string entity_type
        string entity_id
        string reviewer_identifier
        string reviewer_qualification
        string verification_status
        string review_decision
        datetime reviewed_at
    }

    FACILITY_SPECIALTY_CODE_DICTIONARY {
        string dictionary_id PK
        string source_system
        string original_specialty_code
        string canonical_specialty_id FK
        string source_id FK
        string evidence_reference
        string verification_status
        string approval_status
    }

    CLINICAL_SOURCES ||--o{ CANONICAL_SPECIALTIES : supports
    CLINICAL_SOURCES ||--o{ SYMPTOM_CONCEPTS : supports
    CLINICAL_SOURCES ||--o{ SYMPTOM_SPECIALTY_MAPPINGS : provides_evidence
    CLINICAL_SOURCES ||--o{ EMERGENCY_RED_FLAG_RULES : provides_evidence
    CLINICAL_SOURCES ||--o{ FACILITY_SPECIALTY_CODE_DICTIONARY : provides_evidence

    SYMPTOM_CONCEPTS ||--o{ SYMPTOM_SPECIALTY_MAPPINGS : mapped_from
    CANONICAL_SPECIALTIES ||--o{ SYMPTOM_SPECIALTY_MAPPINGS : mapped_to
    CANONICAL_SPECIALTIES o|--o{ FACILITY_SPECIALTY_CODE_DICTIONARY : referenced_by

    classDef master fill:#12345B,stroke:#55A9F5,color:#F0F7FF,stroke-width:2px;
    classDef clinical fill:#263954,stroke:#8DB7E8,color:#F1F6FF,stroke-width:1.5px;
    classDef governance fill:#153D54,stroke:#36B8B0,color:#E5FFFC,stroke-width:1.5px;

    class CLINICAL_SOURCES master;
    class CANONICAL_SPECIALTIES,SYMPTOM_CONCEPTS,SYMPTOM_SPECIALTY_MAPPINGS,EMERGENCY_RED_FLAG_RULES,FACILITY_SPECIALTY_CODE_DICTIONARY clinical;
    class CLINICAL_REVIEW_AUDIT_LOG governance;
```

**Relationship note:** `clinical_review_audit_log` uses a polymorphic `entity_type` and `entity_id` reference rather than a conventional foreign key. This allows it to record review history for multiple governed entity types.

### 6.4 Database Table Classification

The 17 application tables are organized into the following groups.

| Domain | Tables | Purpose |
|---|---:|---|
| Source Management | 1 | Original source information and pricing scope |
| Facility Management | 3 | Hospitals, geographic metadata and facility records |
| Professional Management | 2 | Professional registry and hospital affiliation infrastructure |
| Clinical Facility Verification | 1 | Verified accreditation records |
| Service Catalogue | 1 | Laboratory and radiology services |
| Diagnostic Pricing | 1 | Diagnostic reference prices |
| Procedure Pricing | 1 | CGHS procedure tariffs |
| Medicine Pricing | 1 | PMBI medicine reference prices |
| Clinical Evidence Management | 2 | Clinical sources and canonical specialties |
| Clinical Concepts & Mapping | 2 | Symptom concepts and specialty mappings |
| Emergency Governance | 1 | Evidence-backed emergency rule infrastructure |
| Clinical Review & Facility Mapping | 1 | Review history and facility specialty-code dictionary |

**Total: 17 application tables — 10 healthcare data tables and 7 clinical infrastructure tables.**

### 6.5 Healthcare Dataset Distribution

The original imported dataset contains **5,254 records** across 10 CSV collections.

| Database Table | Records | Data Classification |
|---|---:|---|
| `sources` | 5 | Data provenance |
| `hospitals` | 233 | Healthcare facility registry |
| `facility_locations` | 233 | Facility location metadata |
| `doctors` | 156 | Healthcare professional registry |
| `doctor_hospital_affiliations` | 0 | Verified affiliation infrastructure |
| `accreditations` | 0 | Accreditation infrastructure |
| `medical_services` | 159 | Diagnostic service catalogue |
| `diagnostic_prices` | 159 | Diagnostic reference prices |
| `procedure_prices` | 1,856 | CGHS Bhopal procedure tariffs |
| `medicine_prices` | 2,453 | PMBI medicine MRPs |
| **Total** | **5,254** | **Imported healthcare records** |

The seven clinical infrastructure tables are separate from these imported records and currently contain no approved clinical mappings or emergency rules.

### 6.6 Important Database Relationships

**1. Source-to-Record Relationships**

The `sources` table acts as the primary provenance reference for the imported healthcare datasets.

Source identifiers are retained across facilities, professionals, medical services and pricing records.

**2. Hospital and Location Relationship**

`hospitals` and `facility_locations` have a one-to-zero-or-one relationship through `hospital_id`.

Location fields are nullable where the original dataset does not provide verified geographic information.

**3. Professional and Hospital Affiliations**

`doctor_hospital_affiliations` acts as a junction table connecting professionals and hospitals.

This supports a many-to-many relationship when verified affiliation records become available.

The currently imported dataset contains zero affiliation records. Therefore, the application must not assume that a professional is associated with a particular hospital.

**4. Medical Services and Diagnostic Prices**

`medical_services` and `diagnostic_prices` have a one-to-zero-or-one relationship.

Each diagnostic price references a unique medical service through `service_id`.

**5. Procedure and Medicine References**

Procedure and medicine records maintain their source relationships independently.

Their prices are reference-list information and are not directly associated with individual hospital quotations.

**6. Clinical Evidence and Approval Relationships**

Clinical source records support specialty definitions, symptom concepts, mappings, emergency rules and facility specialty-code definitions.

Production approval requires the appropriate evidence and clinical review conditions.

### 6.7 Data Integrity and Provenance

The database preserves the original characteristics and limitations of the imported sources.

- Missing diagnostic prices remain `NULL`.
- Deleted or cross-reference CGHS procedure records retain their exclusion flags and missing rates.
- Zero-MRP medicine records retain their original values and are not classified as free medicines.
- Missing facility coordinates and address information remain unavailable.
- Empty affiliation and accreditation tables do not produce fabricated relationships or claims.
- Source identifiers and pricing classifications are retained for traceability.

### 6.8 Database Migration and Integrity Management

Database schema evolution is managed through Alembic migrations.

The migration system maintains a versioned history of changes to the application schema.

The database architecture enforces:
- Primary-key constraints.
- Foreign-key relationships.
- Unique constraints.
- Check constraints.
- Nullable-value boundaries.
- Referential integrity.
- Database indexes.

PostgreSQL `pg_trgm` is enabled in the `extensions` schema, with eight GIN trigram indexes supporting typo-tolerant search across selected healthcare fields.

### 6.9 Database Design Principles

The Arogyaone database follows these principles:

- **Relational Integrity:** Healthcare entities maintain explicit and validated relationships.
- **Source Traceability:** Imported records preserve links to their source metadata.
- **Null Preservation:** Missing information is not replaced with assumed values.
- **Domain Separation:** Healthcare records and clinical governance infrastructure remain logically separated.
- **Controlled Clinical Approval:** Unverified information cannot become an approved production recommendation.
- **Scalable Schema Evolution:** Alembic supports controlled changes as the platform develops.



## 07. AI Assistant Architecture

Arogyaone integrates Google's Gemini models through the official Google Gen AI SDK to provide natural-language interaction with its healthcare information platform.

The AI assistant follows a database-grounded retrieval architecture in which the language model interacts with healthcare information through a controlled set of backend retrieval tools rather than accessing the database directly.

The architecture combines model orchestration, validated function calling, existing healthcare service modules, PostgreSQL retrieval and structured response generation.

### 7.1 AI Assistant Architecture Diagram

```mermaid id="a7f3c2"
flowchart TB

    USER(["USER"])

    subgraph API["ASSISTANT API LAYER"]
        direction TB
        CHAT["POST /api/v1/assistant/chat"]
        VALIDATE["Request Validation<br/>Input Limits • Safety Boundaries"]
        RESPONSE["Response Validation<br/>Structured JSON Response"]
        CHAT --> VALIDATE
    end

    USER --> CHAT

    subgraph ORCHESTRATION["AI ORCHESTRATION LAYER"]
        direction TB

        ASSIST["Assistant Service<br/>Request Context • Tool Rounds"]

        MODEL_SELECTOR["Gemini Provider Adapter<br/>Model Selection & Error Handling"]

        GUARD["Tool Validation<br/>Allowlist • Argument Validation"]

        ASSIST --> MODEL_SELECTOR
        ASSIST --> GUARD
    end

    VALIDATE --> ASSIST

    subgraph MODELS["GOOGLE GEMINI MODEL LAYER"]
        direction LR

        PRIMARY["GEMINI HELIUM<br/>Primary Model"]

        FALLBACK["GEMINI 3.5 FLASH-LITE<br/>Fallback Model"]

        PRIMARY -.->|"Confirmed model-specific<br/>quota exhaustion"| FALLBACK
    end

    MODEL_SELECTOR --> PRIMARY
    MODEL_SELECTOR -.->|"Eligible fallback attempt"| FALLBACK

    PRIMARY -->|"Final response / Tool call"| ASSIST
    FALLBACK -->|"Final response / Tool call"| ASSIST

    ASSIST -->|"Validated tool request"| GUARD

    subgraph TOOLS["NINE READ-ONLY RETRIEVAL TOOLS"]
        direction TB

        subgraph SEARCH_TOOLS["DISCOVERY & SEARCH"]
            direction LR
            T1["search_facilities"]
            T2["search_professionals"]
            T3["search_services"]
            T4["search_diagnostic_prices"]
            T5["search_procedure_prices"]
            T6["search_medicines"]
        end

        subgraph COST_TOOLS["COST & COMPARISON"]
            direction LR
            T7["estimate_reference_cost"]
            T8["compare_facilities"]
        end

        T9["get_source_information"]
    end

    GUARD --> T1
    GUARD --> T2
    GUARD --> T3
    GUARD --> T4
    GUARD --> T5
    GUARD --> T6
    GUARD --> T7
    GUARD --> T8
    GUARD --> T9

    subgraph SERVICES["EXISTING BACKEND SERVICE LAYER"]
        direction LR

        S1["Healthcare<br/>Search Services"]
        S2["Pricing<br/>Services"]
        S3["Cost & Comparison<br/>Services"]
        S4["Source & Provenance<br/>Services"]
    end

    T1 --> S1
    T2 --> S1
    T3 --> S1
    T4 --> S2
    T5 --> S2
    T6 --> S2
    T7 --> S3
    T8 --> S3
    T9 --> S4

    subgraph DATABASE["DATABASE LAYER"]
        direction TB
        ORM["SQLAlchemy 2.x<br/>psycopg v3"]
        DB[("SUPABASE<br/>POSTGRESQL 17")]

        ORM --> DB
    end

    S1 --> ORM
    S2 --> ORM
    S3 --> ORM
    S4 --> ORM

    DB -->|"Retrieved records"| SERVICES
    SERVICES -->|"Validated tool results"| GUARD
    GUARD -->|"Tool results"| ASSIST

    ASSIST -->|"Final assistant response"| RESPONSE
    RESPONSE -->|"HTTP JSON Response"| USER

    classDef user fill:#0B1735,stroke:#60A5FA,color:#EAF4FF,stroke-width:2px;
    classDef api fill:#12345B,stroke:#55A9F5,color:#F0F7FF,stroke-width:1.8px;
    classDef orchestration fill:#153D54,stroke:#36B8B0,color:#E5FFFC,stroke-width:1.7px;
    classDef models fill:#263954,stroke:#8DB7E8,color:#F1F6FF,stroke-width:1.8px;
    classDef tools fill:#17466B,stroke:#46B6DE,color:#F3FAFF,stroke-width:1.5px;
    classDef services fill:#13504E,stroke:#38C6B5,color:#E8FFFB,stroke-width:1.6px;
    classDef database fill:#103C57,stroke:#43C8C0,color:#E8FFFC,stroke-width:2px;

    class USER user;
    class CHAT,VALIDATE,RESPONSE api;
    class ASSIST,MODEL_SELECTOR,GUARD orchestration;
    class PRIMARY,FALLBACK models;
    class T1,T2,T3,T4,T5,T6,T7,T8,T9 tools;
    class S1,S2,S3,S4 services;
    class ORM,DB database;
```

### 7.2 AI Technology Stack

| Technology | Responsibility |
|---|---|
| **Google Gemini** | Natural-language understanding and response generation |
| **Gemini Helium** | Primary AI model |
| **Gemini 3.5 Flash-Lite** | Secondary fallback model |
| **Google Gen AI SDK** | Provider communication and function calling |
| **FastAPI** | Assistant REST API |
| **Pydantic v2** | Input and output validation |
| **SQLAlchemy 2.x** | Controlled database retrieval |
| **Supabase PostgreSQL** | Source of healthcare information |

### 7.3 Primary and Fallback Model Strategy

Arogyaone uses a two-model configuration to improve AI availability when a particular model reaches its quota.

| Model | Role | Model Identifier |
|---|---|---|
| **Gemini Helium** | Primary model | `gemini-helium` |
| **Gemini 3.5 Flash-Lite** | Fallback model | `gemini-3.5-flash-lite` |

**Primary Model Execution**

- Incoming assistant requests are initially processed using Gemini Helium.
- Successful responses continue through the normal validation and response pipeline.
- The fallback model is not invoked unnecessarily.

**Automatic Model Fallback**

- The backend identifies a confirmed model-specific quota-exhaustion error.
- It attempts the fallback model once for the unresolved generation operation.
- Existing request context and completed tool results are preserved.
- The fallback response undergoes the same validation requirements.
- The primary model configuration is not permanently replaced.

**Failure Handling**

- Invalid credentials do not trigger fallback.
- Unsupported requests do not trigger fallback.
- Unrelated provider errors do not silently switch models.
- If both models are unavailable, the API returns a standardized provider error instead of fabricating an answer.

Both models use the same backend-configured API credential.

### 7.4 Nine Read-Only Retrieval Tools

The AI assistant operates through nine allow-listed retrieval tools.

These tools connect natural-language requests to existing Arogyaone backend services.

| No. | Tool | Function |
|---:|---|---|
| 01 | `search_facilities` | Search healthcare facilities using available verified attributes. |
| 02 | `search_professionals` | Retrieve registered healthcare professional information. |
| 03 | `search_services` | Search the available medical service catalogue. |
| 04 | `search_diagnostic_prices` | Retrieve diagnostic reference-price information. |
| 05 | `search_procedure_prices` | Retrieve CGHS Bhopal procedure tariffs. |
| 06 | `search_medicines` | Search medicine records and source-listed MRPs. |
| 07 | `estimate_reference_cost` | Generate itemized reference-cost estimates. |
| 08 | `compare_facilities` | Compare available verified facility attributes. |
| 09 | `get_source_information` | Retrieve source metadata and pricing provenance. |

### 7.5 Retrieval and Response Generation Workflow

The assistant follows a controlled function-calling workflow.

1. **User Request:** The user submits a natural-language question through the assistant interface.
2. **Request Processing:** FastAPI validates the incoming request and passes it to the assistant service.
3. **Model Selection:** The Gemini provider adapter selects the primary model or performs an eligible fallback attempt.
4. **Tool Selection:** Gemini can request one or more of the approved retrieval operations.
5. **Tool Validation:** The backend validates the requested tool name and arguments against the allowlist and Pydantic schemas.
6. **Database Retrieval:** Existing backend service functions execute controlled, parameterized PostgreSQL queries.
7. **Tool Response:** Retrieved records are returned to the assistant orchestrator with their source and pricing information.
8. **Response Generation:** Gemini processes the retrieved information and generates a natural-language answer.
9. **Response Validation:** The backend validates the final response before returning it to the frontend.

The model does not receive unrestricted SQL access and cannot execute database-write operations through its retrieval tools.

### 7.6 Data Grounding and Source Provenance

The AI assistant is designed to answer questions using actual Arogyaone database records rather than fabricated healthcare information.

Key requirements include:

- Healthcare facts are grounded in retrieved PostgreSQL records.
- Source identifiers and pricing classifications are preserved.
- Missing diagnostic prices remain unavailable.
- Zero-MRP medicine records are not interpreted as free medicines.
- CGHS procedure tariffs are identified as reference rates rather than hospital quotations.
- Unverified hospital affiliations and service availability are not inferred.
- Unsupported information is communicated as unavailable.

### 7.7 Clinical Safety Boundaries

The AI assistant operates within the approved scope of Arogyaone's healthcare discovery and information functionality.

It does not provide:

- Disease diagnoses.
- Clinical treatment recommendations.
- Medication prescriptions or dosage instructions.
- Unverified symptom-to-specialty recommendations.
- Emergency severity classifications.
- Unverified emergency response instructions.

The Phase 7 clinical navigation infrastructure remains fail-closed until the required clinical evidence, source permissions and qualified approvals are available.

### 7.8 Stateless Assistant and Privacy

The assistant API is designed to operate without persistent conversation storage.

- Conversation history is not stored in PostgreSQL by default.
- Raw symptom descriptions are not intentionally persisted or logged.
- Gemini credentials remain on the backend.
- Retrieval tools are restricted to approved read-only operations.
- Sensitive provider and database credentials are excluded from API responses and operational logs.

The backend does not implement login or JWT authentication as part of the current assistant architecture.

### 7.9 AI Architecture Principles

- **Database Grounding:** Responses rely on actual backend retrieval rather than fabricated knowledge.
- **Controlled Tool Access:** The model operates through validated, allow-listed backend operations.
- **Model Resilience:** An eligible primary-model quota exhaustion can trigger a single fallback attempt.
- **Context Preservation:** Completed retrieval results are preserved during model fallback.
- **Data Provenance:** Retrieved healthcare information retains its original source context.
- **Error Transparency:** Provider failures are reported rather than hidden through simulated responses.
- **Clinical Safety:** Unapproved clinical functionality remains disabled.
