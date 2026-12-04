
# ProcureAI

### Agentic AI-Powered Procurement Intelligence Platform

![Python](https://img.shields.io/badge/Python-3.11-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688)
![LangGraph](https://img.shields.io/badge/LangGraph-Multi--Agent-orange)
![Qdrant](https://img.shields.io/badge/Qdrant-Vector_Database-red)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Database-blue)
![Docker](https://img.shields.io/badge/Docker-Containerized-2496ED)
![Tests](https://img.shields.io/badge/Local_Tests-656_Passed-success)
![CI](https://github.com/MaddikuntlaDeepthi/ProcureAI/actions/workflows/ci.yml/badge.svg)

## Project Overview

ProcureAI is an enterprise-oriented Agentic AI platform
designed to automate and support procurement decision-making
through intelligent agents, retrieval-augmented generation,
structured tool calling and deterministic business rules.

The platform integrates natural language understanding,
supplier intelligence, quotation evaluation, invoice
validation, policy retrieval and human-in-the-loop workflows
into a unified procurement intelligence system.

ProcureAI is an engineering portfolio project built using
synthetic enterprise procurement data.

## Business Problem

Traditional procurement operations involve:

- Manual supplier verification.
- Time-consuming quotation comparisons.
- Complex procurement policy interpretation.
- Invoice discrepancies and payment risks.
- Fragmented procurement information.
- Limited decision traceability.

ProcureAI addresses these challenges through AI-assisted
decision support, automated validation and explainable
recommendations while retaining human oversight.

## Key Features

| Feature | Implementation |
|---|---|
| AI Procurement Copilot | Natural language procurement assistant |
| Multi-Agent Architecture | LangGraph supervisor and specialized agents |
| Policy Intelligence | Hybrid RAG with source citations |
| Supplier Intelligence | Structured PostgreSQL queries |
| Quotation Evaluation | Deterministic eligibility and cost screening |
| Invoice Validation | Three-way invoice matching |
| Tool Calling | Structured and validated AI function execution |
| MCP Integration | Model Context Protocol server and client |
| Human Oversight | Persistent review workflows |
| AI Security | Prompt injection detection and access control |
| Monitoring | Session-level latency and token monitoring |
| Deployment | Docker Compose |
| Automated Testing | Pytest and GitHub Actions |

## System Architecture

```mermaid
flowchart TD
    U[Business User] --> UI[Streamlit Dashboard]
    UI --> API[FastAPI Backend]
    API --> SEC[Authentication and Security Guards]
    SEC --> LG[LangGraph Supervisor]

    LG --> PA[Policy Agent]
    LG --> SA[Supplier Agent]
    LG --> PRA[Procurement Agent]
    LG --> IA[Invoice Agent]

    PA --> RAG[Hybrid RAG Pipeline]
    RAG --> QD[Qdrant Vector Database]
    RAG --> BM[BM25 Retrieval]

    SA --> TR[Secured Tool Registry]
    PRA --> TR
    IA --> TR

    TR --> DB[PostgreSQL]
    TR --> BR[Deterministic Business Rules]

    PA --> LLM[Groq LLM]
    SA --> LLM
    PRA --> LLM
    IA --> LLM

    PRA --> HR[Human Review]
    IA --> HR

    HR --> CP[PostgreSQL Checkpoints]

    MCP[MCP Server] --> TR
    MC[MCP Client] --> MCP

    LG --> OUT[Validated Response]
    HR --> OUT
    OUT --> UI
```

## Multi-Agent Architecture

### Supervisor Agent

Classifies user requests and routes them to the
appropriate specialized agent.

### Policy Agent

Retrieves relevant procurement policies using hybrid
semantic and keyword retrieval and generates
source-grounded responses.

### Supplier Agent

Retrieves supplier and product information through
validated database tools.

### Procurement Agent

Extracts procurement requirements and evaluates
quotations against budget, quantity, delivery,
supplier eligibility and warranty constraints.

### Invoice Agent

Performs three-way matching between purchase orders,
goods receipt notes and supplier invoices.

## RAG Pipeline

```mermaid
flowchart LR
    A[PDF Documents] --> B[Document Loading]
    B --> C[Text Extraction]
    C --> D[Token-Based Chunking]
    D --> E[MiniLM Embeddings]
    E --> F[Qdrant]

    Q[User Query] --> G[Semantic Search]
    Q --> H[BM25 Search]
    F --> G
    G --> I[Reciprocal Rank Fusion]
    H --> I
    I --> J[Relevant Context]
    J --> K[Grounded Response]
    K --> L[Source Citations]
```

### Retrieval Configuration

- Embedding model: all-MiniLM-L6-v2
- Embedding dimensions: 384
- Chunk size: 200 tokens
- Chunk overlap: 40 tokens
- Vector database: Qdrant
- Keyword retrieval: BM25
- Fusion strategy: Reciprocal Rank Fusion
- Metadata filtering and document identifier matching
- Source citations and insufficient-information handling

## Invoice Intelligence

The three-way matching engine compares:

1. Purchase Order
2. Goods Receipt Note
3. Supplier Invoice

Validation includes:

- Supplier and product consistency.
- Ordered and invoiced quantities.
- Accepted goods quantities.
- Unit price consistency.
- Tax and invoice calculations.
- Goods receipt availability.
- Quality inspection status.

### Decision Outcomes

| Status | Recommendation |
|---|---|
| MATCHED | READY_FOR_HUMAN_APPROVAL |
| ON_HOLD | WAIT_FOR_DELIVERY |
| MISMATCH | DO_NOT_PAY |

Financial calculations and matching decisions are
implemented using deterministic Python logic rather
than relying on LLM-generated calculations.

## Procurement Evaluation

Supplier quotations are screened using:

- Supplier verification.
- Supplier risk classification.
- Available quantity.
- Budget compliance.
- Delivery deadline.
- Warranty requirements.
- Estimated tax-inclusive procurement cost.

Eligible quotations are presented as candidates
for human review.

The system does not autonomously select a final
supplier, authorize purchases or execute payments.

## Responsible AI and Security

ProcureAI implements multiple security layers:

- Input validation.
- Prompt injection detection.
- Role-based tool access control.
- Structured tool argument validation.
- Sensitive data protection.
- Tool output validation.
- Restricted tool execution.
- Security audit logging.
- API key authentication.
- Human-in-the-loop review.
- Deterministic financial safeguards.

Financial execution is explicitly disabled.

## Technology Stack

| Layer | Technologies |
|---|---|
| Programming | Python |
| Generative AI | Groq API, GPT-OSS |
| Agent Orchestration | LangGraph, LangChain Core |
| Embeddings | Sentence Transformers, PyTorch |
| Retrieval | Qdrant, BM25, Hybrid Search |
| Database | PostgreSQL, SQLAlchemy |
| Migrations | Alembic |
| Backend | FastAPI, Pydantic, Uvicorn |
| Frontend | Streamlit, Plotly |
| Document Processing | PyMuPDF, ReportLab |
| Tool Integration | MCP, Structured Function Calling |
| Testing | Pytest |
| DevOps | Docker, Docker Compose, GitHub Actions |
| Version Control | Git, GitHub |

## Synthetic Enterprise Dataset

| Entity | Records |
|---|---:|
| Suppliers | 10 |
| Products | 20 |
| Quotations | 60 |
| Purchase Orders | 50 |
| Goods Receipts | 18 |
| Invoices | 39 |
| Supplier Performance | 100 |
| Total | 297 |

### Document Intelligence Dataset

| Metric | Value |
|---|---:|
| Generated PDF documents | 172 |
| Document chunks | 173 |
| Indexed vectors | 173 |
| Embedding dimensions | 384 |

All records and procurement documents are synthetic.

## Evaluation and Testing

Results obtained during local development:

| Evaluation | Result |
|---|---|
| Automated regression tests | 656 passed |
| Procurement request extraction | 20/20 cases |
| Agent tool-calling benchmark | 25/25 cases |
| Hybrid retrieval evaluation | 10/10 cases |
| Document extraction | 172/172 documents |
| Dataset integrity | 297 records, zero errors |
| Agent benchmark average latency | 1.15 seconds |
| Agent benchmark P95 latency | 1.85 seconds |

These results represent controlled synthetic test
scenarios, not production performance guarantees.

## Application Dashboard

The Streamlit application provides seven modules:

1. Executive Overview
2. AI Copilot
3. Supplier Intelligence
4. Procurement Evaluation
5. Invoice Intelligence
6. Human Review Center
7. AI Monitoring

Dashboard screenshots will be added here.

## API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /api/v1/health | Application health |
| GET | /api/v1/dashboard | Procurement statistics |
| GET | /api/v1/suppliers | Supplier records |
| GET | /api/v1/products | Product records |
| GET | /api/v1/invoices | Invoice records |
| POST | /api/v1/assistant | Agentic AI assistant |
| POST | /api/v1/review | Human review submission |

Protected endpoints require an X-API-Key header.

## Project Structure

```text
ProcureAI/
├── app/
│   ├── agents/
│   ├── api/
│   ├── core/
│   ├── database/
│   ├── guardrails/
│   ├── llm/
│   ├── prompts/
│   ├── rag/
│   ├── schemas/
│   ├── services/
│   ├── tools/
│   └── workflows/
├── frontend/
├── mcp_server/
├── evaluation/
├── scripts/
├── tests/
├── alembic/
├── .github/workflows/
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── requirements.lock.txt
├── .env.example
└── README.md
```

## Installation and Setup

### Prerequisites

- Git
- Docker Desktop or Docker Engine
- Docker Compose
- Groq API key for live AI functionality
- Internet access for initial dependency and model downloads

### 1. Clone the repository

```bash
git clone https://github.com/MaddikuntlaDeepthi/ProcureAI.git
cd ProcureAI
```

### 2. Configure environment variables

Linux or macOS:

```bash
cp .env.example .env
```

Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Update the environment file with:

- A strong PostgreSQL password.
- A valid Groq API key.
- A securely generated application API key.

Never commit the actual .env file.

### 3. Build and start services

```bash
docker compose up -d --build
```

### 4. Initialize the application

```bash
docker compose exec backend python -m scripts.initialize_project
```

The initialization pipeline generates synthetic datasets,
validates business rules, applies database migrations,
imports records, generates PDFs, extracts document text,
creates document chunks, indexes vectors and initializes
persistent LangGraph checkpoint storage.

### 5. Access the application

| Service | URL |
|---|---|
| Streamlit Dashboard | http://localhost:8501 |
| Swagger API Documentation | http://localhost:8000/docs |
| API Health | http://localhost:8000/api/v1/health |

### 6. Run automated tests

```bash
docker compose exec backend python -m pytest tests/ -q
```

### 7. Stop application services

```bash
docker compose down
```

Named database volumes are preserved.

## Continuous Integration

GitHub Actions is configured to perform:

- Docker Compose configuration validation.
- Backend and frontend image builds.
- Fresh environment initialization.
- Dependency compatibility checks.
- Automated regression testing.
- Application health checks.
- Test report generation.
- CI environment cleanup.

The pipeline uses dummy credentials for mocked AI tests.

## Current Limitations

- The platform uses synthetic procurement data.
- Deployment is currently local and containerized.
- Live LLM functionality depends on external API availability.
- RAG responses are not guaranteed to be factually correct.
- Prompt injection detection is heuristic.
- Authentication uses a local demonstration API key.
- Human review dashboard history is session-based.
- Dependency lock files are provided but are not yet
  enforced by the Docker builds.
- MCP is implemented as a separate local integration.
- No autonomous purchasing or payment execution.
- Not intended for production financial operations.

## Future Enhancements

- Enterprise SSO and record-level authorization.
- Distributed workflow coordination.
- Centralized review and monitoring dashboards.
- ERP and enterprise procurement integrations.
- Advanced retrieval evaluation and reranking.
- Model and dependency version pinning.
- Cloud deployment and infrastructure automation.
- Production-grade observability.

## Author

**Maddikuntla Deepthi**

AI Engineering | Generative AI | Agentic AI | Machine Learning

- [LinkedIn](https://www.linkedin.com/in/deepthi-maddikuntla-7470b0280/)
- [GitHub](https://github.com/MaddikuntlaDeepthi)

---

ProcureAI demonstrates the integration of modern AI
engineering, deterministic business logic, backend
systems and responsible AI principles into an
enterprise-oriented procurement intelligence platform.

## Application Screenshots

ProcureAI provides seven integrated modules for procurement intelligence, AI-assisted analysis, financial reconciliation, human oversight and AI observability.

All screenshots demonstrate the application running locally with synthetic enterprise data.

### 1. Executive Dashboard

![Executive Dashboard](docs/screenshots/01_dashboard.png)

<details>
<summary>Dashboard Analytics and Operational Insights</summary>

![Dashboard Analytics](docs/screenshots/01b_dashboard_analytics.png)

![Operational Insights](docs/screenshots/01c_dashboard_insights.png)

</details>

### 2. AI Procurement Copilot

Natural language assistance with specialized AI agents, policy retrieval, document citations and controlled tool execution.

![AI Copilot](docs/screenshots/02_ai_copilot.png)

### 3. Supplier Intelligence

Supplier discovery, verification, risk classification, eligibility screening and performance analysis.

![Supplier Intelligence](docs/screenshots/03_suppliers.png)

<details>
<summary>Supplier Analytics and Individual Profiles</summary>

![Supplier Analytics](docs/screenshots/03b_supplier_analytics.png)

![Supplier Profile](docs/screenshots/03c_supplier_profile.png)

</details>

### 4. Procurement Intelligence

Product discovery, cost estimation, quotation evaluation and rule-based supplier screening.

![Procurement Management](docs/screenshots/04_procurement.png)

<details>
<summary>Procurement Workspace and Evaluation Results</summary>

![Procurement Workspace](docs/screenshots/04c_procurement_workspace.png)

![Procurement Results](docs/screenshots/04b_procurement_results.png)

</details>

### 5. Invoice Intelligence

Deterministic three-way matching between purchase orders, invoices and goods receipts.

![Invoice Matching](docs/screenshots/05_invoice_matching.png)

<details>
<summary>Invoice Matching and Exception Detection</summary>

#### Mismatched Invoice

![Invoice Mismatch](docs/screenshots/05b_invoice_mismatch.png)

#### Successfully Matched Invoice

![Matched Invoice](docs/screenshots/05c_invoice_matched.png)

</details>

### 6. Human Review and Governance

Human-in-the-loop workflow interruption, recommendation review and controlled workflow resumption.

![Human Review Center](docs/screenshots/06a_review_center.png)

<details>
<summary>Review Details, Decisions and Completion</summary>

![Review Details](docs/screenshots/06b_review_details.png)

![Review Decision](docs/screenshots/06c_review_decision.png)

![Review Completed](docs/screenshots/06d_review_completed.png)

</details>

### 7. AI Monitoring and Observability

Session-level monitoring of agent utilization, workflow outcomes, token consumption, latency and execution history.

![AI Monitoring](docs/screenshots/07a_ai_monitoring.png)

<details>
<summary>Token Analytics, Execution History and Governance</summary>

![Token and Latency Analytics](docs/screenshots/07b_token_latency_analytics.png)

![Execution History](docs/screenshots/07c_execution_history.png)

![AI Governance](docs/screenshots/07d_governance.png)

</details>

> ProcureAI is an enterprise-oriented demonstration platform. AI recommendations are advisory. Purchase authorization, payment authorization and financial execution are disabled.
