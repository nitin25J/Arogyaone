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
