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

Arogyaone uses **FastAPI** to handle API requests, validate data, execute business logic and communicate with PostgreSQL.

### Backend System Architecture

```mermaid
flowchart TB
    A["Frontend API Client"]
    B["FastAPI Application<br/>CORS · Rate Limiting · Logging"]
    C["API Router"]

    A --> B --> C

    C --> D["Healthcare APIs"]
    C --> E["Workspace APIs"]
    C --> F["AI Assistant API"]

    D --> G["Healthcare Services<br/>Search · Pricing · Comparison"]
    E --> H["Workspace Services<br/>Preferences · Budget · Care Plans"]
    F --> I["AI Orchestration<br/>9 Read-only Retrieval Tools"]

    G --> J["SQLAlchemy ORM"]
    H --> J
    I --> G
    I <--> K["Google Gemini<br/>Primary + Fallback"]

    J <--> L[("Supabase PostgreSQL")]

    G --> M["API Response"]
    H --> M
    K --> M
    M --> A

    classDef api fill:#123D60,stroke:#38BDF8,color:#FFFFFF,stroke-width:2px
    classDef service fill:#164E45,stroke:#27C9C1,color:#FFFFFF,stroke-width:2px
    classDef ai fill:#34305B,stroke:#A78BFA,color:#FFFFFF,stroke-width:2px
    classDef data fill:#263746,stroke:#94A3B8,color:#FFFFFF,stroke-width:2px

    class A,B,C,D,E,F api
    class G,H,M service
    class I,K ai
    class J,L data
```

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

### Core Backend Modules

- **API Layer:** Handles healthcare discovery, pricing, comparisons, cost estimation, workspace operations and AI requests.
- **Validation & Security:** Validates API payloads and checks anonymous workspace access.
- **Service Layer:** Implements search, pricing calculations, preferences, budgets and care-plan operations.
- **Database Layer:** Uses SQLAlchemy and PostgreSQL for structured data storage.
- **AI Integration:** Connects Google Gemini with nine approved, read-only retrieval tools.
- **Core Infrastructure:** Manages configuration, CORS, logging, exception handling and rate limiting.
- **Migration Management:** Uses Alembic to manage database schema changes.

### Workspace Security

Arogyaone uses anonymous workspace authentication through the `X-Workspace-Token` header. Tokens are hashed before database storage, validated by backend dependencies and can be revoked.

This provides workspace-level access control, not user login or JWT authentication.

## 06. Database Architecture

Arogyaone uses **Supabase PostgreSQL 17** as its relational database, with SQLAlchemy for database operations and Alembic for schema migrations.

### Database Architecture Diagram

```mermaid
flowchart TB
    API["FastAPI Services"]
    ORM["SQLAlchemy ORM"]
    DB[("Supabase PostgreSQL 17")]

    API --> ORM
    ORM <--> DB

    subgraph DATABASE["DATABASE DOMAINS"]
        direction LR

        subgraph HEALTH["Healthcare Data — 10 Tables"]
            H1["Sources"]
            H2["Hospitals & Locations"]
            H3["Doctors & Affiliations"]
            H4["Accreditations & Services"]
            H5["Diagnostic · Procedure<br/> & Medicine Prices"]
        end

        subgraph CLINICAL["Clinical Governance — 7 Tables"]
            C1["Clinical Governance<br/> & Routing Data"]
        end

        subgraph WORKSPACE["Workspace Data — 5 Tables"]
            W1["Workspaces"]
            W2["Preferences"]
            W3["Budget Plans & Expenses"]
            W4["Care Plans"]
        end
    end

    DB --- H1
    DB --- C1
    DB --- W1

    classDef application fill:#123D60,stroke:#38BDF8,color:#FFFFFF,stroke-width:2px
    classDef healthcare fill:#164E45,stroke:#27C9C1,color:#FFFFFF,stroke-width:2px
    classDef clinical fill:#493B22,stroke:#D6A84B,color:#FFFFFF,stroke-width:2px
    classDef workspace fill:#34305B,stroke:#A78BFA,color:#FFFFFF,stroke-width:2px

    class API,ORM application
    class DB application
    class H1,H2,H3,H4,H5 healthcare
    class C1 clinical
    class W1,W2,W3,W4 workspace
```

### Database Structure

| Data Domain | Tables | Purpose |
|---|---:|---|
| Healthcare | 10 | Facilities, professionals, services, prices and sources |
| Clinical Governance | 7 | Clinical governance and routing infrastructure |
| Workspace | 5 | Anonymous workspaces, preferences, budgets, expenses and care plans |
| **Total** | **22** | |

### Workspace Relationships

- One workspace can have associated preferences and a budget plan.
- A workspace can contain multiple planned expenses.
- A workspace can manage multiple care plans.
- Planned expenses can optionally reference a budget plan.

### Database Management

- **PostgreSQL:** Stores structured application data.
- **SQLAlchemy:** Maps application models to database tables.
- **Alembic:** Maintains version-controlled database migrations.
- **Foreign Keys:** Enforce relational integrity.
- **Row-Level Security:** Enabled by the workspace migrations on PostgreSQL.

**Database Principle:** Structured storage, relational integrity, source provenance and persistent workspace data.

### AI Access Restrictions

The AI assistant uses approved retrieval tools and existing backend services. It does not have arbitrary SQL execution or database write permissions.

**Backend Principle:** Modular APIs, validated requests, controlled workspace access and database-grounded responses.
