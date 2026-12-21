# Arogyaone

### Explore healthcare. Understand reference costs. Make informed choices.

Arogyaone is a source-aware healthcare discovery and reference-cost transparency platform focused initially on Madhya Pradesh, India.

It integrates healthcare facility information, professional registries, medical services, diagnostic prices, procedure tariffs and medicine reference prices into one unified platform.

**Key Objectives**
- Discover healthcare facilities and medical professionals.
- Explore healthcare services and available reference prices.
- Compare facilities using available verified information.
- Estimate reference costs with transparent source attribution.
- Access healthcare information through an AI-powered assistant.

**Technology:** React, TypeScript, FastAPI, Python, PostgreSQL and Google Gemini.

**Project Focus:** Healthcare discovery, cost transparency and informed decision-making.

> Arogyaone provides healthcare information and reference-cost estimates. It does not replace professional medical advice or guarantee actual treatment costs.

## 02. Core Features

Arogyaone brings healthcare discovery, reference-cost information and personal planning into one platform.

### Healthcare Discovery
- Search healthcare facilities and medical professionals.
- Explore diagnostic services, procedures and medicines.
- Access available source and facility information.

### Cost Transparency
- Explore diagnostic, procedure and medicine reference prices.
- Estimate healthcare costs using available pricing data.
- Compare facilities using available attributes without artificial rankings.

### Personal Healthcare Planning
- Save preferences through anonymous workspaces.
- Manage budgets and planned healthcare expenses.
- Create, update and track personal care-plan checklists.

### AI-Powered Assistant
- Interact with healthcare information using natural language.
- Retrieve information through approved, read-only backend tools.
- Receive source-grounded responses with clear data limitations.

### Data Transparency
- Preserve source attribution and pricing context.
- Distinguish reference prices from actual hospital charges.
- Display unavailable or missing information without fabricating values.

**Platform Principle:** Reliable information, transparent costs and informed healthcare decisions.

## 03. System Architecture

Arogyaone follows a layered architecture that separates the user interface, backend business logic, data storage and AI-powered information retrieval.

### Architecture Diagram

```mermaid
flowchart TB
    U["User"]

    subgraph FE["Frontend Layer"]
        UI["React 19 + TypeScript"]
        ROUTES["Application Pages & Components"]
        API["Centralized API Client"]
        UI --> ROUTES
        ROUTES --> API
    end

    subgraph BE["Backend Layer"]
        REST["FastAPI REST API"]
        SERVICE["Business Logic & Services"]
        AI["AI Assistant Orchestration"]
        REST --> SERVICE
        REST --> AI
    end

    subgraph DATA["Data Layer"]
        DB[("Supabase PostgreSQL")]
        INGEST["Data Ingestion & Validation"]
        SOURCES["Verified Data Sources"]
        SOURCES --> INGEST
        INGEST --> DB
    end

    GEMINI["Google Gemini API"]

    U --> UI
    API <-->|"HTTP / JSON"| REST
    SERVICE <-->|"SQLAlchemy"| DB
    AI -->|"Read-only retrieval tools"| SERVICE
    AI <-->|"Model requests & responses"| GEMINI

    classDef frontend fill:#123D60,stroke:#27C9C1,color:#FFFFFF,stroke-width:2px
    classDef backend fill:#123D60,stroke:#38BDF8,color:#FFFFFF,stroke-width:2px
    classDef database fill:#164E45,stroke:#27C9C1,color:#FFFFFF,stroke-width:2px
    classDef external fill:#263746,stroke:#94A3B8,color:#FFFFFF,stroke-width:1.5px

    class U,UI,ROUTES,API frontend
    class REST,SERVICE,AI backend
    class DB,INGEST database
    class SOURCES,GEMINI external
```

### Architecture Layers

| Layer | Responsibility | Technology |
|---|---|---|
| Frontend | User interface and application state | React, TypeScript, Vite |
| API | Request handling and validation | FastAPI, Pydantic |
| Services | Business logic and data operations | Python, SQLAlchemy |
| Database | Structured healthcare and workspace data | Supabase PostgreSQL |
| AI | Natural-language interaction and retrieval | Google Gemini |
| Ingestion | Source validation and data loading | Python |

### Communication Flow

1. Users interact with the React frontend.
2. The centralized API client sends HTTP requests to FastAPI.
3. Backend services validate requests and perform database operations.
4. PostgreSQL supplies structured healthcare and workspace information.
5. The AI assistant uses approved read-only retrieval tools when required.
6. Results are returned to the frontend for display.

**Architecture Principle:** Modular components, centralized API communication, structured data storage and source-grounded information retrieval.


## 04. Frontend Architecture

Arogyaone uses a component-based frontend built with React and TypeScript. Its structure separates application pages, reusable UI components, shared state and API communication.

### Technology Stack

| Technology | Purpose |
|---|---|
| React 19 | Component-based user interface |
| TypeScript 5.8 | Static typing |
| Vite | Development server and build tool |
| React Router 7 | Application navigation |
| Tailwind CSS 4 | Styling and responsive layouts |
| Lucide React | Interface icons |
| Fetch API | Backend HTTP communication |

### Application Structure

| Module | Responsibility |
|---|---|
| Dashboard | Healthcare overview and workspace preferences |
| Healthcare Discovery | Search facilities, professionals and services |
| Facility Comparison | Compare available facility attributes |
| Cost Estimator | Estimate costs from available reference prices |
| Budget Planner | Manage budgets and planned expenses |
| My Care Plans | Manage personal care-plan checklists |
| Medical Reports | Local file-selection preview |
| AI Assistant | Natural-language healthcare information retrieval |
| Preferences & Privacy | Manage workspace preferences and privacy controls |

### Frontend Code Organization

```text
frontend/
├── public/
│   └── images/
├── src/
│   ├── components/
│   │   ├── layout/
│   │   ├── onboarding/
│   │   └── ui/
│   ├── context/
│   │   └── WorkspaceContext.tsx
│   ├── pages/
│   ├── services/
│   │   └── api.ts
│   ├── types/
│   │   └── api.ts
│   ├── utils/
│   ├── App.tsx
│   └── main.tsx
├── index.html
├── package.json
└── vite.config.ts
```

### State and API Management

- **Centralized API Client:** `services/api.ts` manages backend requests through `VITE_API_BASE_URL`.
- **Shared Workspace State:** `WorkspaceContext.tsx` manages workspace initialization, preferences, budgets and care plans.
- **Type Safety:** `types/api.ts` defines TypeScript interfaces for API requests and responses.
- **Workspace Persistence:** An anonymous workspace token is stored in browser local storage; persistent workspace data is retrieved from the backend.
- **Temporary UI State:** Comparison selections and estimator cart items use session storage.

**Note:** Medical Reports currently supports local browser file selection and preview only. It does not perform backend upload, OCR or medical analysis.


## 05. Backend Architecture

Arogyaone uses **FastAPI** to expose REST APIs, validate requests and coordinate business logic between the frontend, application services and PostgreSQL database.

### Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.13 | Backend language |
| FastAPI | REST API framework |
| Pydantic v2 | Request and response validation |
| SQLAlchemy 2.x | Database ORM |
| Alembic | Database migrations |
| Psycopg 3 | PostgreSQL connectivity |
| Pytest | Backend testing |

### Backend System Architecture

The following diagram illustrates the backend's major components and their interactions, from incoming HTTP requests to database operations and AI-powered retrieval.

```mermaid
flowchart TB
    CLIENT["React Frontend<br/>Centralized API Client"]
    HTTP["HTTP Request<br/>JSON Payload + Headers"]

    subgraph CORE["BACKEND CORE & MIDDLEWARE"]
        direction TB
        APP["FastAPI Application"]
        CORS["CORS Middleware"]
        RATE["Rate Limiting"]
        EXCEPTION["Exception Handling"]
        LOG["Structured Logging<br/>Sensitive Data Redaction"]
        CONFIG["Centralized Settings<br/>Environment Configuration"]

        APP --> CORS
        CORS --> RATE
        RATE --> EXCEPTION
        EXCEPTION --> LOG
        CONFIG -.-> APP
        CONFIG -.-> RATE
        CONFIG -.-> LOG
    end

    subgraph API["API LAYER — ROUTERS & ENDPOINTS"]
        direction TB

        V1["API v1 Router"]

        subgraph PUBLIC["Public Healthcare APIs"]
            direction LR
            HEALTH["Health & Metadata"]
            FAC["Facilities"]
            PRO["Professionals"]
            SERV["Medical Services"]
            PRICE["Diagnostic / Procedure / Medicine Prices"]
            SEARCH["Search & Suggestions"]
            COMP["Facility Comparisons"]
            COST["Cost Estimates"]
            SOURCE["Source Information"]
        end

        subgraph PRIVATE["Workspace-Scoped APIs"]
            direction LR
            WORK["Workspaces"]
            PREF["Preferences"]
            BUDGET["Budget & Expenses"]
            CARE["Care Plans"]
        end

        ASSIST["AI Assistant API"]

        V1 --> HEALTH
        V1 --> FAC
        V1 --> PRO
        V1 --> SERV
        V1 --> PRICE
        V1 --> SEARCH
        V1 --> COMP
        V1 --> COST
        V1 --> SOURCE
        V1 --> WORK
        V1 --> PREF
        V1 --> BUDGET
        V1 --> CARE
        V1 --> ASSIST
    end

    subgraph VALIDATION["VALIDATION & ACCESS CONTROL"]
        direction TB
        SCHEMA["Pydantic v2 Schemas<br/>Request / Response Validation"]
        AUTH["Workspace Authentication<br/>X-Workspace-Token"]
        TOKEN["Token Verification<br/>Hash, Expiry & Revocation"]
    end

    subgraph SERVICES["APPLICATION SERVICE LAYER"]
        direction TB

        subgraph HEALTH_SERVICES["Healthcare Services"]
            direction LR
            FS["Facility & Professional Services"]
            SS["Search & Service Catalogue"]
            PS["Pricing Services"]
            CS["Comparison Service"]
            ES["Cost Estimation Service"]
            SOS["Source Information Service"]
        end

        subgraph WORK_SERVICES["Workspace Services"]
            direction LR
            WS["Workspace Service"]
            PRS["Preferences Service"]
            BS["Budget Service"]
            CPS["Care Plan Service"]
        end

        AOS["AI Assistant Orchestration"]
    end

    subgraph AI["AI PROVIDER & RETRIEVAL"]
        direction TB
        TOOLS["Nine Allow-listed<br/>Read-Only Retrieval Tools"]
        PROVIDER["Google Gen AI SDK<br/>Provider Adapter"]
        PRIMARY["Primary Model<br/>Gemini Helium"]
        FALLBACK["Fallback Model<br/>Gemini 3.5 Flash-Lite"]
        RESPONSE["Grounded Response<br/>Validation & Formatting"]

        AOS --> TOOLS
        AOS <--> PROVIDER
        PROVIDER --> PRIMARY
        PROVIDER --> FALLBACK
        PRIMARY --> RESPONSE
        FALLBACK --> RESPONSE
    end

    subgraph DATA["DATABASE ACCESS LAYER"]
        direction TB
        ORM["SQLAlchemy ORM Models"]
        SESSION["Database Session & Engine"]
        MIGRATION["Alembic Migration Management"]

        subgraph DB["SUPABASE POSTGRESQL"]
            direction TB
            HDB[("Healthcare Data<br/>Facilities, Professionals,<br/>Services, Prices & Sources")]
            CDB[("Clinical Governance<br/>7 Governance Tables")]
            WDB[("Workspace Data<br/>Workspaces, Preferences,<br/>Budgets, Expenses & Care Plans")]
        end

        ORM --> SESSION
        SESSION <--> HDB
        SESSION <--> CDB
        SESSION <--> WDB
        MIGRATION -.-> DB
    end

    CLIENT --> HTTP
    HTTP --> APP
    LOG --> V1

    FAC --> SCHEMA
    PRO --> SCHEMA
    SERV --> SCHEMA
    PRICE --> SCHEMA
    COMP --> SCHEMA
    COST --> SCHEMA
    SEARCH --> SCHEMA
    SOURCE --> SCHEMA
    WORK --> SCHEMA
    PREF --> SCHEMA
    BUDGET --> SCHEMA
    CARE --> SCHEMA
    ASSIST --> SCHEMA
    HEALTH --> SCHEMA

    SCHEMA --> FS
    SCHEMA --> SS
    SCHEMA --> PS
    SCHEMA --> CS
    SCHEMA --> ES
    SCHEMA --> SOS

    WORK --> AUTH
    PREF --> AUTH
    BUDGET --> AUTH
    CARE --> AUTH
    AUTH --> TOKEN
    TOKEN --> WS

    WORK --> WS
    PREF --> PRS
    BUDGET --> BS
    CARE --> CPS
    ASSIST --> AOS

    TOOLS --> FS
    TOOLS --> SS
    TOOLS --> PS
    TOOLS --> CS
    TOOLS --> ES
    TOOLS --> SOS

    FS --> ORM
    SS --> ORM
    PS --> ORM
    CS --> ORM
    ES --> ORM
    SOS --> ORM
    WS --> ORM
    PRS --> ORM
    BS --> ORM
    CPS --> ORM

    RESPONSE --> ASSIST
    ASSIST --> CLIENT

    classDef client fill:#123D60,stroke:#27C9C1,color:#FFFFFF,stroke-width:2px
    classDef core fill:#263746,stroke:#38BDF8,color:#FFFFFF,stroke-width:1.5px
    classDef api fill:#123D60,stroke:#38BDF8,color:#FFFFFF,stroke-width:2px
    classDef security fill:#493B22,stroke:#D6A84B,color:#FFFFFF,stroke-width:2px
    classDef service fill:#164E45,stroke:#27C9C1,color:#FFFFFF,stroke-width:2px
    classDef ai fill:#34305B,stroke:#A78BFA,color:#FFFFFF,stroke-width:2px
    classDef database fill:#164E45,stroke:#27C9C1,color:#FFFFFF,stroke-width:2px

    class CLIENT,HTTP client
    class APP,CORS,RATE,EXCEPTION,LOG,CONFIG core
    class V1,HEALTH,FAC,PRO,SERV,PRICE,SEARCH,COMP,COST,SOURCE,WORK,PREF,BUDGET,CARE,ASSIST api
    class SCHEMA,AUTH,TOKEN security
    class FS,SS,PS,CS,ES,SOS,WS,PRS,BS,CPS service
    class AOS,TOOLS,PROVIDER,PRIMARY,FALLBACK,RESPONSE ai
    class ORM,SESSION,MIGRATION,HDB,CDB,WDB database
```

### Core Backend Modules

- **API Layer:** Provides healthcare discovery, pricing, cost estimation, comparison, assistant and workspace endpoints.
- **Validation Layer:** Uses Pydantic schemas to validate request payloads and response structures.
- **Authentication:** Validates anonymous workspace ownership using `X-Workspace-Token`.
- **Service Layer:** Implements healthcare retrieval, pricing calculations, workspace management and persistence.
- **Database Layer:** Uses SQLAlchemy models and database sessions to interact with PostgreSQL.
- **AI Integration:** Uses Google Gemini with approved, read-only retrieval tools.
- **Core Infrastructure:** Provides configuration, CORS, exception handling, logging and rate limiting.
- **Migration Management:** Uses Alembic to manage database schema changes.

### Workspace Security

Arogyaone uses anonymous workspace authentication. Workspace tokens are hashed before database storage, validated through backend dependencies and can be revoked.

This provides workspace-level access control, not user login or JWT authentication.

### AI Access Restrictions

The AI assistant interacts with approved retrieval tools and existing backend services. It does not receive arbitrary SQL execution or database write permissions.

**Backend Principle:** Modular API design, validated requests, controlled workspace access, reusable business services and database-grounded responses.
