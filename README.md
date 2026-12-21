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

Arogyaone follows a modular, layered architecture that separates frontend presentation, backend API processing, business logic, data persistence and AI orchestration.

The architecture connects a React-based frontend with a FastAPI backend, where specialized service modules handle healthcare discovery, advanced search, reference-cost calculations, facility comparison and AI-assisted data retrieval.

Supabase PostgreSQL acts as the central data layer, while Google Gemini provides natural-language interaction through controlled, database-grounded retrieval tools.

### 3.1 High-Level Architecture Diagram

```mermaid
flowchart TB

    USER(["USER / BROWSER"])

    subgraph FRONTEND["FRONTEND LAYER — REACT + VITE"]
        direction TB

        APP["React Application<br/>TypeScript + Vite"]

        subgraph UI_MODULES["APPLICATION MODULES"]
            direction LR
            DASH["Dashboard"]
            DISC["Healthcare<br/>Discovery"]
            COMP["Facility<br/>Comparison"]
            EST["Cost<br/>Estimator"]
            ASSIST["AI Assistant"]
        end

        API_CLIENT["API Communication Layer<br/>Centralized API Client"]

        APP --> UI_MODULES
        UI_MODULES --> API_CLIENT
    end

    USER --> APP

    subgraph BACKEND["BACKEND LAYER — FASTAPI"]
        direction TB

        GATEWAY["FastAPI Application<br/>CORS • Middleware • Request IDs<br/>Rate Limiting • Error Handling"]

        ROUTER["Versioned API Router<br/>/api/v1/*"]

        subgraph API_MODULES["API ENDPOINT MODULES"]
            direction LR
            FAC_API["Facility API"]
            PRO_API["Professional API"]
            PRICE_API["Pricing APIs"]
            SEARCH_API["Search API"]
            COST_API["Cost & Comparison APIs"]
            AI_API["Assistant API"]
            CLINICAL_API["Clinical Navigation Gate"]
        end

        subgraph SERVICES["BUSINESS LOGIC — SERVICE LAYER"]
            direction TB

            CORE_SVC["Healthcare Services<br/>Facilities • Professionals • Services"]

            PRICE_SVC["Pricing Services<br/>Diagnostics • Procedures • Medicines"]

            SEARCH_SVC["Advanced Search Engine<br/>Fuzzy Matching • Relevance Ranking"]

            COST_SVC["Cost Estimation &<br/>Facility Comparison"]

            SOURCE_SVC["Source & Provenance Services"]

            AI_SVC["AI Assistant Orchestrator<br/>Tool Dispatch • Response Validation"]

            CLINICAL_SVC["Clinical Governance & Navigation<br/>Fail-Closed • Approval Gated"]
        end

        GATEWAY --> ROUTER
        ROUTER --> API_MODULES

        FAC_API --> CORE_SVC
        PRO_API --> CORE_SVC
        PRICE_API --> PRICE_SVC
        SEARCH_API --> SEARCH_SVC
        COST_API --> COST_SVC
        AI_API --> AI_SVC
        CLINICAL_API --> CLINICAL_SVC

        CORE_SVC --> SOURCE_SVC
        PRICE_SVC --> SOURCE_SVC
        COST_SVC --> SOURCE_SVC
    end

    API_CLIENT <-->|HTTPS / JSON| GATEWAY

    subgraph AI_PROVIDER["EXTERNAL AI PROVIDER — GOOGLE GEMINI"]
        direction LR

        PRIMARY["Gemini Helium<br/>Primary Model"]

        FALLBACK["Gemini 3.5 Flash-Lite<br/>Fallback Model"]
        
        PRIMARY -.->|"Confirmed model-specific<br/>quota exhaustion"| FALLBACK
    end

    AI_SVC <-->|Generation / Response| PRIMARY
    AI_SVC <-->|Fallback generation / Response| FALLBACK

    subgraph RETRIEVAL["CONTROLLED AI RETRIEVAL LAYER"]
        direction TB

        DISPATCH["Validated Tool Dispatcher"]

        subgraph TOOLS["NINE READ-ONLY RETRIEVAL TOOLS"]
            direction LR
            T1["Facility &<br/>Professional Search"]
            T2["Service & Price<br/>Search"]
            T3["Reference Cost<br/>Estimation"]
            T4["Facility<br/>Comparison"]
            T5["Source<br/>Information"]
        end

        DISPATCH --> TOOLS
    end

    AI_SVC --> DISPATCH

    T1 --> CORE_SVC
    T2 --> PRICE_SVC
    T3 --> COST_SVC
    T4 --> COST_SVC
    T5 --> SOURCE_SVC

    subgraph DATA_LAYER["DATA LAYER — SUPABASE POSTGRESQL"]
        direction TB

        ORM["SQLAlchemy 2.x<br/>psycopg v3"]

        DB[("SUPABASE<br/>POSTGRESQL 17")]

        subgraph ENTITIES["HEALTHCARE DATA ENTITIES — 10 TABLES"]
            direction LR
            HOSP["Hospitals &<br/>Locations"]
            DOC["Healthcare<br/>Professionals"]
            SERV["Medical<br/>Services"]
            PRICES["Diagnostic &<br/>Procedure Prices"]
            MED["Medicine<br/>Prices"]
            SRC["Sources &<br/>Provenance"]
            REL["Affiliations &<br/>Accreditations"]
        end

        subgraph CLINICAL["CLINICAL INFRASTRUCTURE — 7 TABLES"]
            direction LR
            SYM["Symptom<br/>Concepts"]
            SPEC["Canonical<br/>Specialties"]
            MAP["Clinical<br/>Mappings"]
            RULES["Emergency<br/>Rules"]
            GOV["Clinical<br/>Governance"]
        end

        ORM --> DB
        DB --> ENTITIES
        DB --> CLINICAL
    end

    CORE_SVC --> ORM
    PRICE_SVC --> ORM
    SEARCH_SVC --> ORM
    COST_SVC --> ORM
    SOURCE_SVC --> ORM
    CLINICAL_SVC --> ORM

    subgraph INGESTION["DATA INGESTION PIPELINE"]
        direction LR

        DATASET["Original Dataset ZIP<br/>10 CSV Collections"]

        VALIDATE["Ingestion & Validation<br/>Normalization • Type Checks<br/>Foreign-Key Validation"]

        DATASET --> VALIDATE
    end

    VALIDATE --> DB

    classDef user fill:#0B1735,stroke:#60A5FA,color:#EAF4FF,stroke-width:2px;
    classDef frontend fill:#12345B,stroke:#55A9F5,color:#F0F7FF,stroke-width:1.8px;
    classDef frontendModule fill:#17466B,stroke:#46B6DE,color:#F3FAFF,stroke-width:1.4px;
    classDef backend fill:#142E59,stroke:#5797EA,color:#F0F5FF,stroke-width:2px;
    classDef api fill:#1A3F70,stroke:#62A5F5,color:#F2F7FF,stroke-width:1.5px;
    classDef service fill:#153D54,stroke:#36B8B0,color:#E5FFFC,stroke-width:1.5px;
    classDef ai fill:#263954,stroke:#8DB7E8,color:#F1F6FF,stroke-width:1.8px;
    classDef retrieval fill:#13504E,stroke:#38C6B5,color:#E8FFFB,stroke-width:1.5px;
    classDef database fill:#103C57,stroke:#43C8C0,color:#E8FFFC,stroke-width:2px;
    classDef entity fill:#14564F,stroke:#4AC7B5,color:#EEFFFA,stroke-width:1.4px;
    classDef clinical fill:#29394D,stroke:#8799AB,color:#E8EEF5,stroke-dasharray:5 4;
    classDef ingestion fill:#3B3451,stroke:#B5A2E8,color:#F7F1FF,stroke-width:1.5px;

    class USER user;
    class APP,API_CLIENT frontend;
    class DASH,DISC,COMP,EST,ASSIST frontendModule;
    class GATEWAY,ROUTER backend;
    class FAC_API,PRO_API,PRICE_API,SEARCH_API,COST_API,AI_API api;
    class CORE_SVC,PRICE_SVC,SEARCH_SVC,COST_SVC,SOURCE_SVC,AI_SVC service;
    class PRIMARY,FALLBACK ai;
    class DISPATCH,T1,T2,T3,T4,T5 retrieval;
    class ORM,DB database;
    class HOSP,DOC,SERV,PRICES,MED,SRC,REL entity;
    class CLINICAL_API,CLINICAL_SVC,SYM,SPEC,MAP,RULES,GOV clinical;
    class DATASET,VALIDATE ingestion;
```

### 3.2 Frontend Layer

The presentation layer is built using React and TypeScript with Vite as the development and build tool.

The frontend provides application modules for:

- Dashboard and healthcare discovery.
- Facility search and comparison.
- Reference-cost estimation.
- AI assistant interaction.
- Additional user-facing navigation and information views.

A centralized API communication layer connects frontend operations to the FastAPI backend through HTTP/JSON requests.

### 3.3 Backend Layer

The backend uses a modular FastAPI architecture.

Its responsibilities are separated into:

- **API Layer:** Handles versioned endpoints, request validation and response generation.
- **Service Layer:** Implements healthcare discovery, search, pricing, cost estimation, comparison and provenance logic.
- **Database Layer:** Uses SQLAlchemy and psycopg for PostgreSQL operations.
- **AI Orchestration Layer:** Manages model requests, validated tool execution and grounded response generation.
- **Clinical Governance Layer:** Enforces approval requirements and prevents unverified clinical recommendations.

### 3.4 Data Layer

Supabase PostgreSQL serves as the central persistence layer.

The database contains 17 domain and clinical infrastructure tables:

- 10 healthcare data tables covering facilities, professionals, services, pricing, medicines and provenance.
- 7 clinical infrastructure tables covering source evidence, symptom concepts, specialties, mappings, emergency rules, reviews and facility specialty-code mappings.

Database migrations are managed through Alembic, while SQLAlchemy provides the application-level ORM interface.

### 3.5 AI Provider and Retrieval Layer

The AI assistant uses Google Gemini through the official Google Gen AI SDK.

The provider configuration includes:

- **Primary:** Gemini Helium (`gemini-helium`).
- **Fallback:** Gemini 3.5 Flash-Lite (`gemini-3.5-flash-lite`).

An eligible model-specific quota-exhaustion error triggers one fallback attempt. Both models share the same controlled retrieval layer.

The retrieval layer provides nine allow-listed, read-only operations that delegate to the existing backend services. The language model does not receive unrestricted database access or permission to modify healthcare records.

### 3.6 Data Ingestion Layer

The original healthcare dataset is processed through a controlled ingestion pipeline.

The pipeline performs:

- CSV and archive validation.
- Field and type normalization.
- Missing-value preservation.
- Foreign-key validation.
- Dependency-aware record insertion.
- Post-ingestion reconciliation.

Original source identifiers and data-integrity flags are retained throughout ingestion.

### 3.7 Clinical Infrastructure Boundary

Clinical navigation is kept separate from the active healthcare discovery and pricing modules.

Although its database models and API infrastructure exist, symptom-to-specialty recommendations and emergency classification remain disabled until verified source evidence and qualified clinical approvals are available.
