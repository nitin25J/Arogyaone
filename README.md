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



