# ClarityAI: Enterprise NLP Incident Management Platform

[![FastAPI](https://img.shields.io/badge/FastAPI-005571?style=for-the-badge&logo=fastapi)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-20232A?style=for-the-badge&logo=react&logoColor=61DAFB)](https://react.dev/)
[![Tailwind CSS v4](https://img.shields.io/badge/Tailwind_CSS_v4-38B2AC?style=for-the-badge&logo=tailwind-css)](https://tailwindcss.com/)
[![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C?style=for-the-badge&logo=pytorch&logoColor=white)](https://pytorch.org/)
[![Hugging Face](https://img.shields.io/badge/%F0%9F%A4%97%20Hugging%20Face-yellow?style=for-the-badge)](https://huggingface.co/)
[![FAISS](https://img.shields.io/badge/FAISS-Facebook_AI-blue?style=for-the-badge)](https://github.com/facebookresearch/faiss)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)

An event-driven, **4-Layer Architecture** designed for high-throughput fintech and banking operations. **ClarityAI** ingests millions of unstructured customer complaints, violently scrubs PII locally at the edge, classifies financial sentiment and intent using specialized transformer networks, performs sub-millisecond duplicate semantic clustering via **FAISS** vector indexing, and automatically synthesizes high-fidelity incident root-cause reviews using Generative AI. 

The frontend dashboard serves as a dark-mode **Security Operations Center (SOC) Command Console** for site reliability engineering (SRE) and bank operations staff.

---

## 🏢 Executive Summary

In enterprise banking and fintech operations, service disruptions (such as payment gateway outages or ATM hardware failures) trigger catastrophic floods of duplicate customer complaints. Legacy ticketing workflows fail because:
1. **PII Vulnerability:** Customer-facing channels leak high-value Indian PII (Aadhaar, PAN, phone numbers, account balances) into downstream database servers, creating compliance and data liability issues.
2. **Operations Center Noise:** During a localized outage, thousands of identical tickets clutter databases, masking new, distinct system failures.
3. **High MTTR (Mean Time to Resolution):** Engineers spend hours manually reviewing logs and ticket notes to extract the actual root-cause of an incident.

**ClarityAI solves this with a highly scalable, event-driven, 4-Layer intelligent pipeline.** By screening customer complaints at the ingestion boundary, ClarityAI strips PII, assesses urgency metrics, categorizes routing channels, and clusters duplicate systemic issues in **real-time** before they become database backlogs. When a specific failure cluster breaches operational frequency limits, the **GenAI Decision Engine** synthesizes the textual noise into a professional, structured SRE incident report—saving hours of engineering investigative work and reducing ticket backlog noise by up to **90%**.

---

## 📐 Systems Architecture & Core Data Flow

The following sequence illustrates the event ingestion lifecycle as a ticket transitions through the 4-layer platform architecture:

```mermaid
graph TD
    %% Define styles
    classDef layerStyle fill:#131B2F,stroke:#3b82f6,stroke-width:2px,color:#fff;
    classDef dbStyle fill:#0F172A,stroke:#10b981,stroke-width:2px,color:#fff;
    classDef extStyle fill:#1E1B4B,stroke:#8b5cf6,stroke-width:2px,color:#fff;

    %% Ingestion Boundary
    subgraph L1 [Layer 1: Secure Ingestion Gateway]
        direction TB
        A[Customer Complaint Payload] -->|HTTP POST /ingest| B[FastAPI Webhook Gateway]
        B --> C[PII Masker: Regex + spaCy NER]
        C -->|Sanitized Event| D[Mock Kafka Queue: Async Background Task]
    end
    
    %% AI Boundary
    subgraph L2 [Layer 2: AI Intelligence Pipeline]
        direction TB
        D -->|Event Consumption| E[Pipeline Worker]
        E --> F[FinBERT Sentiment: yiyanghkust/finbert-tone]
        E --> G[Zero-Shot Intent Classifier: distilbart-mnli-12-3]
        F -->|Extracts Financial Urgency| H[Enriched Event Payload]
        G -->|Maps Category UPI / Cards / Loans| H
    end

    %% Vector Boundary
    subgraph L3 [Layer 3: Vector Core - Semantic Deduplication]
        direction TB
        H --> I[Sentence-BERT: all-MiniLM-L6-v2]
        I -->|384D Dense Vector| J[L2 Normalization]
        J --> K[FAISS IndexFlatIP Search]
        K -->|Dual-Threshold Check| L{Score >= 0.68?}
        L -->|Yes: Duplicate| M[Map to Existing Systemic Cluster]
        L -->|No: New Issue| N[Initialize Brand New Cluster]
    end

    %% Storage & GenAI Boundary
    subgraph L4 [Layer 4: Relational Storage & Decision Engine]
        direction TB
        M --> O[(ACID Database: SQLite/PostgreSQL)]
        N --> O
        O --> P[DecisionEngine Daemon]
        P -->|Cluster Size >= 3| Q[GenAI Incident Report Synthesizer]
        Q -->|Escalate Status| R[SOC Command Console UI]
    end

    %% Styling Application
    class L1,L2,L3,L4 layerStyle;
    class O dbStyle;
    class R extStyle;
```

---

## 🛠️ Deep Dive: "Under the Hood" Mechanics

### 🛡️ Layer 1: Secure Ingestion Gateway (PII Redaction)
To maintain absolute data compliance, customer text must never reach the database or messaging layers with raw PII. ClarityAI utilizes a strict **two-step hybrid pipeline** combining deterministic regular expressions and contextual deep learning:

1. **Deterministic Regular Expressions (PAN/Aadhaar/Accounts):**
   * **Aadhaar Redaction:** Detects standard 12-digit Indian national identity numbers, covering both spaced (`\b\d{4}\s\d{4}\s\d{4}\b`) and continuous formats (`\b\d{12}\b`).
   * **PAN Redaction:** Screens for standard Permanent Account Number alphanumeric formats using regex character structures (`\b[A-Z]{5}\d{4}[A-Z]{1}\b`).
   * **Financial Identifiers:** Scrubs phone numbers (`\b\d{10}\b`) and account/credit card identifiers spanning 13–16 digits (`\b\d{13,16}\b`).
2. **Contextual Named Entity Recognition (NER):**
   * Raw text is processed via a lightweight **spaCy English model** (`en_core_web_sm`).
   * The pipeline iterates through extractable entities, matching the `PERSON` tag to aggressively scrub customer names (e.g., "Dev Patel" is instantly replaced with `[NAME_REDACTED]`).
3. **Async Queue Buffering:**
   * To prevent HTTP requests from blocking, the sanitized text is routed through a synchronous response.
   * Instantly, FastAPI delegates downstream model analysis to an async background task (`publish_to_queue`), which simulates writing to an Apache Kafka broker topic. This ensures sub-10ms response times.

---

### 🧠 Layer 2: AI Intelligence Pipeline (Sentiment & Intent Classification)
Once the payload is buffered, the event worker feeds the clean string through two localized Hugging Face models running on-prem:

1. **Financial Sentiment Extraction (`yiyanghkust/finbert-tone`):**
   * A BERT-based sequence classification model fine-tuned specifically for financial texts.
   * It extracts nuanced labels: `Negative`, `Neutral`, and `Positive`.
   * These labels are mathematically converted to a normalized **Urgency Metric** used by priority routers:
     
     $$\text{Urgency Metric} = \begin{cases} 
       1.0 & \text{if Sentiment} = \text{Negative} \\
       0.5 & \text{if Sentiment} = \text{Neutral} \\
       0.1 & \text{if Sentiment} = \text{Positive} 
     \end{cases}$$

2. **Zero-Shot Incident Classification (`valhalla/distilbart-mnli-12-3`):**
   * Instead of restricting classification to strict static categories, the engine applies natural language inference (NLI).
   * It routes tickets based on banking macro-workflows:
     * `UPI and Digital Payments`
     * `Credit Cards`
     * `Loans and Mortgages`
     * `Account Management`
     * `KYC and Onboarding`
   * Downstream workflows consume the category with the highest NLI confidence score.

---

### 🕸️ Layer 3: The Vector Core (Semantic Deduplication & Clustering)
To identify systemic issues in real-time without querying massive SQL tables, the platform uses a high-performance vector search engine:

1. **Vector Generation:**
   * Text is parsed by the `all-MiniLM-L6-v2` Sentence-Transformer model, outputting a high-fidelity **384-dimensional dense vector** representing the semantic meaning of the complaint.
2. **Cosine Similarity in FAISS:**
   * High-dimensional cosine similarity is defined as:
     
     $$\text{Cosine Similarity}(\mathbf{A}, \mathbf{B}) = \frac{\mathbf{A} \cdot \mathbf{B}}{\|\mathbf{A}\|_2 \|\mathbf{B}\|_2}$$

   * By applying L2-normalization to incoming vectors ($\|\mathbf{A}\|_2 = \|\mathbf{B}\|_2 = 1.0$) via `faiss.normalize_L2(vector)`, the calculation simplifies to a pure Inner Product.
   * Similarity search is performed in sub-microseconds using the FAISS **`IndexFlatIP`** vector space.
3. **Dual-Threshold Ingestion Strategy:**
   
   ```
   [Similarity Score S]
      |
      +---> S >= 0.68 -----------------> High-Confidence Duplicate -> Map to Existing Cluster
      |
      +---> 0.40 <= S < 0.68 ----------> Semi-Related Match ---------> Log for SRE Debugging
      |
      +---> S < 0.40 ------------------> Zero Relationship ----------> Initialize Fresh Cluster
   ```

   * **$\text{Score} \ge 0.68$ (Noise Threshold):** The complaint represents a repeating systemic issue. It is automatically clustered under the matching parent incident.
   * **$0.40 \le \text{Score} < 0.68$ (Noise Floor):** The incident is mathematically related, but not a duplicate (logged for SRE debugging).
   * **$\text{Score} < 0.40$:** Completely distinct; a fresh database cluster is established.

---

### ⚙️ Layer 4: Relational Storage & GenAI Decision Engine
All transactional records are structured under an ACID-compliant relational DB framework. The system implements a hierarchical SQLAlchemy schema:

```
[Systemic Cluster Table]
  - id (Primary Key)
  - cluster_name (String)
  - status (Open / Escalated_to_Engineering / Resolved)
  - llm_summary (Text)
       |
       +--- (One-to-Many Relationship)
               |
     [Ticket Table]
       - id (Primary Key)
       - sanitized_text (Text)
       - workflow_category (String)
       - urgency_metric (Float)
       - cluster_id (Foreign Key)
```

#### Automated Escalation Daemon
Every time a new ticket is appended to a systemic cluster, the **`DecisionEngine`** evaluates the group's severity. 
1. If the cluster size breaches the operational frequency threshold ($\ge 3$ tickets), it automatically locks the cluster status.
2. It aggregates all active tickets in the group and dispatches them to a Generative AI model (Synthesizer Daemon).
3. The LLM processes the raw user complaints and outputs a concise, structured engineering assessment containing a suggested root cause (e.g., payment server reconciliation failures).
4. The dashboard displays the live generated report, and the status changes from `Open` to `Escalated_to_Engineering` to instantly notify SRE teams.

---

## 🖥️ Operations Hub Dashboard

The React frontend operates as an active security Operations Hub, engineered in a sleek **dark-mode matrix layout**:

* **Real-time Synchronization:** Polls the backend every **2 seconds** to reflect concurrent traffic fluctuations during load tests.
* **KPI Telemetry Blocks:** Monitors active cluster size, total ticket ingestion rate, system-wide **Deduplication Rate**, and the general **Urgency Index**.
* **System Volume Analytics:** Rendered using interactive **Recharts** bar graphs, charting incoming volumes across UPI, Cards, and Loans.
* **Systemic Clusters Matrix:** Displaying active clusters. Clicking **Trigger GenAI Synthesis** manually overrides thresholds, generating the incident summary immediately.
* **Live Activity Feed:** A real-time scrolling terminal showing raw incoming tickets, marked by category and their precise FAISS similarity match percentage.

---

## 🚀 Local Setup Instructions

Follow these step-by-step instructions to clone the project, configure local models, start servers, and run performance stress tests on a local Windows machine.

### 📋 Prerequisites
Ensure you have the following installed on your machine:
* **Python 3.10** or higher
* **Node.js** (v18+) & **npm**

---

### 🐍 1. Backend Setup & Virtual Environment

Clone the repository and navigate to the project root:
```powershell
cd d:\clarity-ai
```

Initialize a local Python virtual environment (`venv`):
```powershell
python -m venv venv
```

Activate the virtual environment:
* **Windows (PowerShell):**
  ```powershell
  .\venv\Scripts\Activate.ps1
  ```
* **Windows (Command Prompt):**
  ```cmd
  .\venv\Scripts\activate.bat
  ```
* **macOS / Linux:**
  ```bash
  source venv/bin/activate
  ```

Upgrade `pip` and install all required machine learning and web API dependencies:
```powershell
pip install --upgrade pip
pip install fastapi uvicorn sqlalchemy spacy transformers torch sentence-transformers faiss-cpu httpx pandas faker
```

Download the English linguistic package for spaCy's Named Entity Recognition (NER) tagger:
```powershell
python -m spacy download en_core_web_sm
```

---

### 📊 2. Synthetic Ingestion Data Preparation

The workspace contains a synthetic data utility that generates massive telemetry rows populated with fake Indian PII (names, phone numbers, Aadhaar, PAN) to train and test Layer 1 masking:
```powershell
python generate_data.py
```
*This outputs a dataset saved directly to `data/mock_banking_complaints.csv` containing 5,000 realistic complaints.*

---

### 🖥️ 3. Run FastAPI Backend Server

Launch the Uvicorn ASGI server hosting the APIs, bound to port 8000:
```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
*The server will download the localized models (`all-MiniLM-L6-v2`, `finbert-tone`, and `distilbart-mnli`) during its initial cold start. Verify the server is running by visiting [http://127.0.0.1:8000/](http://127.0.0.1:8000/).*

---

### 🎨 4. Run Vite Frontend Dashboard

Open a **separate terminal window**, navigate to the dashboard directory, install dependencies, and start the development server:
```powershell
cd d:\clarity-ai\dashboard
npm install
npm run dev
```
*The React SOC Dashboard is now live at [http://localhost:5173/](http://localhost:5173/).*

---

### ⚡ 5. High-Throughput Pipeline Stress Testing

To simulate an enterprise payment gateway outage, the platform includes a concurrent async stress testing script. This engine utilizes `httpx` to shoot **10,000 concurrent payloads** into the FastAPI gateway, using semaphores to maintain a steady flood of 50 requests per millisecond:

1. Keep the dashboard running in your browser at `http://localhost:5173/` (using its 2-second fast polling interval).
2. Open a **third terminal**, activate the virtual environment, and trigger the stress engine:
   ```powershell
   .\venv\Scripts\activate
   python stress_test.py
   ```
3. Watch the terminal log real-time progress benchmarks:
   ```
   [START] Initializing high-throughput stress engine...
   [TARGET] Targeting: http://127.0.0.1:8000/api/v1/tickets
   [INFO] Flooding system with 10000 concurrent payloads...
   [STATUS] Ingested 1000/10000 tickets... (Elapsed: 4.82s)
   [STATUS] Ingested 2000/10000 tickets... (Elapsed: 9.38s)
   ...
   [DONE] STRESS TEST COMPLETE: Ingested 10000 items in 47.12 seconds!
   ```
4. Observe the Vite dashboard instantly visualising the surge: charts rising, and the KPI cards dynamically reflecting the deduplication rates!

---

## 🗺️ Future Roadmap

Moving this localized platform into production will focus on three key architectural improvements:

### 🐳 1. Enterprise Containerization (Docker)
Build a multi-stage `Dockerfile` to separate model downloads from execution layers. A `docker-compose.yml` config will orchestration services:
* **`clarity-api`**: Auto-scaled FastAPI containers behind an Nginx reverse proxy.
* **`clarity-worker`**: Dedicated background workers reading from an actual Kafka/Redpanda broker.
* **`clarity-frontend`**: React assets optimized, built, and served via a lightweight Alpine Nginx cluster.

### 🌲 2. Distributed Vector Database Upgrade
To scale past local RAM constraints imposed by local in-memory FAISS indices (`IndexFlatIP`), the vector indexing layer will transition to an enterprise database service:
* **Pinecone / Milvus / pgvector:** Enables millions of high-dimensional history records with distributed sharding, real-time metadata filtering, and persistent SSD backing storage.

### 📚 3. Retrieval-Augmented Generation (RAG) SRE Assistant
Integrating local banking knowledge bases and service runbooks with the GenAI engine. SREs will not only receive a synthesized incident description but also an **AI-recommended remediation runbook** fetched via semantic lookup on bank documentation:
```
[Incident Spike] -> [LLM Synthesis] -> [RAG Query on Bank Playbooks] -> [Suggested Mitigation Plan in SRE Report]
```
