# ClarityAI: Intelligent Incident Management Platform (Overview)

ClarityAI is an event-driven, **4-Layer intelligent pipeline** designed for modern fintech and banking environments. It helps financial institutions automatically manage, cluster, and resolve high volumes of unstructured customer complaints in real-time. By leveraging edge privacy filters, localized AI classification, and Generative AI analysis, ClarityAI empowers Operations and Site Reliability Engineering (SRE) teams to resolve systemic failures faster while maintaining strict data privacy compliance.

---

## 🏢 Executive Summary

In enterprise banking, a single service disruption (such as a UPI payment gateway failure or credit card server outage) can trigger thousands of customer complaints. This results in:
1. **Compliance Risks (PII Leakage):** Customer-facing support messages often leak high-value personal identifiable information (PII) like Aadhaar numbers, PAN cards, phone numbers, or account details.
2. **Operations Center Noise:** Duplicate complaints flood database servers and dashboards during an outage, making it difficult for SREs to spot new, unrelated system failures.
3. **High MTTR (Mean Time to Resolution):** Engineers waste valuable hours manually combing through hundreds of repetitive complaints to figure out the actual root-cause of an incident.

**ClarityAI solves these challenges automatically:**
- **PII Scrubbing at Ingestion:** Private customer details are redacted immediately upon arrival.
- **Semantic Deduplication:** Incoming tickets are analyzed using sentence embeddings and clustered under matching parent incidents in sub-milliseconds.
- **Generative AI Root-Cause Synthesis:** When a cluster reaches a threshold (e.g., 3+ related issues), the GenAI engine writes a structured, professional SRE-ready incident report summarizing the root-cause.
- **Security Operations Center Console:** An intuitive dark-mode dashboard provides real-time tracking, volume charts, deduplication KPIs, and incident escalation controls.

---

## 📐 Systems Architecture & Data Flow

ClarityAI processes incoming messages through four distinct functional layers. Below is a compact view of how a customer complaint traverses the platform:

```mermaid
graph LR
    %% Style Definitions
    classDef layerStyle fill:#131B2F,stroke:#3b82f6,stroke-width:1.5px,color:#fff;
    classDef dbStyle fill:#0f172a,stroke:#10b981,stroke-width:1.5px,color:#fff;
    classDef uiStyle fill:#1e1b4b,stroke:#8b5cf6,stroke-width:1.5px,color:#fff;

    %% Data Flow
    subgraph L1 [Layer 1: Secure Ingestion]
        A[Complaint Payload] --> B[FastAPI Gateway]
        B --> C[PII Masker]
        C --> D[Async Kafka Queue]
    end

    subgraph L2 [Layer 2: AI Pipeline]
        E[Worker] --> F[Sentiment Analysis]
        E --> G[Intent Classifier]
        F & G --> H[Enriched Event]
    end

    subgraph L3 [Layer 3: Vector Core]
        I[Semantic Check] --> J[FAISS Search]
        J --> K{Duplicate?}
    end

    subgraph L4 [Layer 4: Storage & GenAI]
        L[(SQLite DB)] --> M[Decision Engine]
        M --> N[GenAI Report Synthesizer]
    end

    D --> E
    H --> I
    K -->|Yes / No| L
    N --> O[SOC Command Console]

    class L1,L2,L3,L4 layerStyle;
    class L dbStyle;
    class O uiStyle;
```

### 🛡️ Layer 1: Secure Ingestion Gateway (Privacy Shield)
- Immediately identifies and blocks sensitive Indian financial identifiers (Aadhaar, PAN, phone numbers, account details) using a hybrid approach of localized text-matching patterns and Named Entity Recognition (NER).
- Handover to downstream processing is buffered asynchronously to keep response times sub-10 milliseconds.

### 🧠 Layer 2: AI Intelligence Pipeline (Sentiment & Intent)
- Categorizes complaints into banking macro-workflows (e.g., `UPI and Digital Payments`, `Credit Cards`, `Loans and Mortgages`).
- Evaluates financial urgency index and operational severity based on customer sentiment analysis.

### 🕸️ Layer 3: The Vector Core (Semantic Deduplication)
- Generates deep mathematical text embeddings to capture the true context and meaning of the complaint.
- Compares new tickets against active incidents via vector search in micro-seconds.
- Automatically clusters duplicates under a single parent issue if they cross the noise threshold.

### ⚙️ Layer 4: Storage & GenAI Decision Engine
- Persists all tickets, clusters, and reports in an ACID-compliant local database.
- Monitors cluster sizes and automatically synthesizes high-fidelity root-cause summaries using Generative AI once frequency limits are crossed.

---

## 🖥️ Operations Console (SOC Command Center)

The operator console dashboard provides live tracking and monitoring for engineering and operations support teams:
- **Key Performance Telemetry:** Real-time visibility into overall **Deduplication Rate**, active incident counts, and urgency metrics.
- **Interactive Metrics Visualization:** Beautiful dark-mode charts showcasing incoming ticket volume and category breakdowns.
- **Live Systemic Clusters:** Dynamic incident cards showing automated LLM summaries and escalation statuses. Support staff can manually trigger GenAI summaries at any time.
- **Activity Console Feed:** A scrolling terminal displaying sanitized incoming complaints, their classified category, and similarity match percentages.
