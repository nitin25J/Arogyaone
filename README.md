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

Arogyaone follows a modular, layered architecture that separates the frontend presentation layer, backend API layer, business logic, database operations and AI orchestration.

The architecture is designed to keep healthcare information database-driven, maintain clear separation between application responsibilities and ensure that AI-generated responses remain grounded in verified database records.

### High-Level Architecture

```mermaid
flowchart LR
    subgraph FRONTEND["PRESENTATION LAYER"]
        direction TB
        USER["User / Browser"]
        UI["React 19 + TypeScript<br/>Vite • React Router • Tailwind CSS"]
        CLIENT["Typed API Client<br/>VITE_API_BASE_URL"]

        USER --> UI --> CLIENT
    end

    subgraph BACKEND["APPLICATION LAYER — FASTAPI"]
        direction TB
        MIDDLEWARE["Application Middleware<br/>CORS • Request IDs<br/>Rate Limiting • Error Handling"]
        ROUTER["Versioned REST API<br/>Health • /api/v1/*"]

        SERVICES["Domain Service Layer<br/>Facilities • Professionals • Services<br/>Pricing • Search • Cost Estimation<br/>Comparison • Source Provenance"]

        ASSISTANT["AI Assistant Orchestrator<br/>Stateless • Bounded Tool Calling"]

        TOOLS["Nine Allow-Listed<br/>Read-Only Retrieval Tools"]

        CLINICAL["Clinical Navigation Gate<br/>Disabled Until Clinical Approval"]

        MIDDLEWARE --> ROUTER
        ROUTER --> SERVICES
        ROUTER --> ASSISTANT
        ROUTER --> CLINICAL
        ASSISTANT -->|Validated tool requests| TOOLS
        TOOLS --> SERVICES
    end

    subgraph DATABASE["DATA LAYER"]
        direction TB
        ORM["SQLAlchemy 2.x<br/>psycopg v3"]
        DB[("Supabase PostgreSQL 17<br/>17 Healthcare / Clinical Tables")]

        SERVICES --> ORM --> DB
    end

    subgraph AI["AI PROVIDER LAYER"]
        direction TB
        PRIMARY["Gemini Helium<br/>Primary Model"]
        FALLBACK["Gemini 3.5 Flash-Lite<br/>Quota-Triggered Fallback"]

        ASSISTANT -->|Model request| PRIMARY
        ASSISTANT -.->|Eligible model-specific quota exhaustion| FALLBACK

        PRIMARY -->|Answer / Tool calls| ASSISTANT
        FALLBACK -->|Answer / Tool calls| ASSISTANT
    end

    CLIENT <-->|HTTPS / JSON| MIDDLEWARE

    subgraph INGESTION["DATA INGESTION PIPELINE"]
        direction LR
        CSV["Original Dataset ZIP<br/>10 CSV Collections"]
        PIPELINE["Validated Ingestion<br/>Normalization • Type Validation<br/>Foreign-Key Checks • Reconciliation"]

        CSV --> PIPELINE
    end

    PIPELINE --> DB

    classDef frontend fill:#EAF2FA,stroke:#1673B9,color:#122B38,stroke-width:1.8px;
    classDef backend fill:#DFECF7,stroke:#0C5F9F,color:#122B38,stroke-width:1.8px;
    classDef service fill:#E2F4F2,stroke:#10A6A3,color:#122B38,stroke-width:1.8px;
    classDef database fill:#D9F1EF,stroke:#27C9C1,color:#122B38,stroke-width:2px;
    classDef ai fill:#E9EDF3,stroke:#34495E,color:#122B38,stroke-width:1.8px;
    classDef clinical fill:#F3F5F6,stroke:#7B8994,color:#46515A,stroke-dasharray:5 5;
    classDef ingestion fill:#FFF5E3,stroke:#D4A746,color:#59441D,stroke-width:1.8px;

    class USER,UI,CLIENT frontend;
    class MIDDLEWARE,ROUTER backend;
    class SERVICES,ASSISTANT,TOOLS service;
    class ORM,DB database;
    class PRIMARY,FALLBACK ai;
    class CLINICAL clinical;
    class CSV,PIPELINE ingestion;
```

### Architecture Layers

| Layer | Technologies | Responsibility |
|---|---|---|
| **Presentation Layer** | React, TypeScript, Vite, React Router, Tailwind CSS | User interface, navigation and communication with backend APIs. |
| **Application Layer** | FastAPI, Python, Pydantic | REST API endpoints, request validation, middleware and standardized responses. |
| **Business Logic Layer** | Python service modules, SQLAlchemy | Healthcare discovery, search, pricing calculations, facility comparison and controlled AI retrieval. |
| **Data Layer** | Supabase PostgreSQL, psycopg v3, Alembic | Structured healthcare records, relational integrity, source provenance and database migrations. |
| **AI Provider Layer** | Google Gemini, Google Gen AI SDK | Natural-language interaction, controlled function calling and model fallback. |
| **Data Ingestion Layer** | Python, CSV processing, ZIP handling | Dataset validation, normalization, relationship checks and controlled database ingestion. |

### Core Architecture Flow

**1. Frontend to Backend Communication**

- The React application communicates with FastAPI through a centralized typed API client.
- API communication uses HTTP requests and JSON responses.
- `VITE_API_BASE_URL` controls the backend API address.
- CORS middleware manages permitted frontend origins.

**2. Backend Request Processing**

- FastAPI receives and validates incoming requests.
- Request middleware handles request IDs, logging and rate limiting.
- Versioned API routers delegate operations to their respective service modules.
- Services execute the required business logic and database queries.

**3. Database Operations**

- SQLAlchemy manages relational database operations.
- psycopg v3 provides PostgreSQL connectivity.
- Supabase PostgreSQL stores healthcare records, pricing references, source metadata and clinical infrastructure.
- Alembic manages database schema evolution.

**4. AI-Assisted Retrieval**

- The assistant sends requests to Gemini Helium as its primary model.
- On eligible model-specific quota exhaustion, it attempts Gemini 3.5 Flash-Lite once.
- Both models use the same nine allow-listed, read-only retrieval tools.
- The backend validates tool calls and obtains actual records through existing service modules.
- Retrieved information, source provenance and pricing classifications are preserved when generating responses.

**5. Controlled Clinical Infrastructure**

- Clinical navigation is implemented as a separate, gated capability.
- Symptom-to-specialty routing and emergency classification remain disabled until verified clinical evidence and qualified approvals are available.
- The AI assistant cannot bypass these restrictions.

**6. Dataset Ingestion**

- The original healthcare dataset is processed through a controlled ingestion pipeline.
- Records undergo normalization, type validation and foreign-key checks before database insertion.
- Imported records retain their source identifiers and data-integrity flags.

### Architectural Design Principles

- **Modularity:** Separate responsibilities across API endpoints, schemas, services and database models.
- **Database-First Design:** Healthcare facts and changing information are retrieved from structured records rather than fabricated in application code.
- **Controlled AI Access:** The language model interacts with approved read-only operations instead of unrestricted database queries.
- **Data Provenance:** Source identifiers and pricing classifications remain traceable throughout the application.
- **Fault Tolerance:** Model-specific quota exhaustion can trigger a controlled secondary-model attempt.
- **Clinical Safety:** Unverified clinical capabilities remain unavailable rather than generating unsupported recommendations.
- **Scalability:** Modular components and centralized configuration provide a foundation for future service expansion.
