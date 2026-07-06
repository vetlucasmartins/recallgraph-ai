# Architecture

## Purpose

RecallGraph AI is a risk-intelligence system for product safety, recalls, suppliers, and regulatory exposure. The architecture is designed to be feasible for one engineer in 1 to 3 months while still demonstrating production-grade AI engineering patterns.

The system has four core jobs:

1. Ingest real public risk data and optional uploaded documents.
2. Convert messy evidence into searchable, traceable, normalized records.
3. Retrieve and reason over evidence with citations and confidence.
4. Produce risk briefs that explain what changed and what action is recommended.

## C4-Style Context View

### Users

- Product safety analyst: investigates recalls, incidents, hazards, and product exposure.
- Compliance or legal reviewer: checks source citations and approves outbound risk briefs.
- Sourcing or supply-chain manager: monitors supplier exposure and disruption risk.
- Portfolio reviewer: evaluates the project as evidence of AI engineering ability.

### External Systems

- openFDA enforcement APIs for device, food, and drug recall enforcement reports.
- CPSC recalls API for consumer product recalls.
- SEC EDGAR APIs for company submissions and XBRL facts.
- GDELT APIs for global news, media attention, and event context.
- NOAA/NWS and NCEI data for alerts, weather disruptions, and incident context.
- Optional uploaded PDFs, scanned labels, invoices, images, and documents.
- Model providers: Hugging Face-hosted or local models first, commercial LLM fallback where useful.

### RecallGraph AI System Boundary

RecallGraph AI owns ingestion jobs, parsing, normalized storage, embeddings, retrieval, risk workflows, evaluation, analyst UI, and observability. It does not own public source data, legal conclusions, or authoritative regulatory decisions.

## Container View

```mermaid
flowchart LR
    Analyst["Analyst / Reviewer"] --> Web["Next.js Analyst UI"]
    Web --> API["FastAPI Backend"]

    API --> Auth["Auth and Tenant Boundary\nMVP: local/demo auth"]
    API --> Query["Risk Query API"]
    API --> Upload["Document Upload API"]
    API --> Reports["Risk Brief API"]

    Query --> Agents["LangGraph Risk Workflow"]
    Reports --> Agents
    Upload --> ObjectStore["S3 / MinIO Raw Object Store"]
    Upload --> Queue["Redis + Dramatiq Queue"]

    subgraph Workers["Background Workers"]
        Ingest["Public API Ingestion Workers"]
        Parse["Document Parsing + OCR Workers"]
        Index["Embedding + Indexing Workers"]
        Score["Risk Signal Scoring Workers"]
    end

    Queue --> Ingest
    Queue --> Parse
    Queue --> Index
    Queue --> Score

    Ingest --> PublicAPIs["openFDA / CPSC / SEC / GDELT / NOAA"]
    Ingest --> ObjectStore
    Parse --> ObjectStore
    Parse --> DB["PostgreSQL + pgvector"]
    Index --> DB
    Score --> DB

    Agents --> Retrieval["LlamaIndex Retrieval Service"]
    Retrieval --> DB
    Retrieval --> ObjectStore
    Agents --> Models["HF Models + Commercial LLM Fallback"]
    Agents --> DB

    API --> DB
    API --> Telemetry["OpenTelemetry / Phoenix / LangSmith"]
    Agents --> Telemetry
    Workers --> Telemetry

    Eval["Pytest + Ragas + DeepEval"] --> API
    Eval --> DB
    Eval --> Telemetry
```

## Core Services

### Web App

- Framework: Next.js with TypeScript.
- Responsibilities:
  - Search products, companies, suppliers, recalls, and risk signals.
  - Upload documents and show parsing/indexing status.
  - Display risk timeline, evidence table, citations, and generated risk brief.
  - Provide human-in-the-loop review for high-impact recommendations.
- Non-goals for MVP:
  - Complex enterprise RBAC.
  - Real-time collaboration.
  - Multi-tenant billing.

### FastAPI Backend

- Owns API contracts, validation, request orchestration, and auth boundary.
- Exposes endpoints for search, risk investigations, document upload, reports, eval triggers, and health checks.
- Keeps model/provider logic behind service adapters so implementation can switch between local Hugging Face models and commercial fallback models.

### Ingestion Workers

- Fetch public source data on a schedule.
- Store immutable raw payloads before transformation.
- Normalize records into typed tables.
- Emit lineage records for each transformed entity and chunk.
- Use idempotency keys based on source, source record ID, content hash, and retrieval timestamp.

### Parsing Workers

- Process uploaded PDFs/images and downloaded filings.
- Extract text, page images, OCR spans, tables, metadata, and document structure.
- Store raw assets in S3/MinIO and extracted artifacts in PostgreSQL.
- Produce chunks and page-level provenance for retrieval.

### Retrieval Service

- Uses LlamaIndex abstractions for documents, nodes, indexes, and retrievers.
- Combines pgvector semantic retrieval with PostgreSQL full-text search and metadata filters.
- Reranks top candidates before answer synthesis.
- Enforces citation requirements and abstains when evidence is weak.

### Agent Workflow Service

- Uses LangGraph to model a bounded risk investigation as a state graph.
- Each node has a narrow role: plan, retrieve, analyze, score, critique, report, or ask for human review.
- State is persisted for audit, retry, and resumability.

### Risk Scoring Service

- Converts evidence into normalized risk signals.
- Scores severity, novelty, velocity, entity exposure, source reliability, and confidence.
- Produces explainable score snapshots rather than opaque model-only outputs.

### Evaluation Service

- Runs local and CI evals against golden datasets.
- Tracks retrieval hit rate, citation precision, groundedness, abstention, trajectory correctness, and cost/latency.
- Fails CI on regressions above threshold.

## Data Flow

1. Scheduler enqueues ingestion jobs for public APIs.
2. Ingestion worker fetches source payloads and stores raw JSON, HTML, PDF, or CSV in object storage.
3. Normalizer maps raw records into canonical products, companies, recalls, filings, news, disruptions, and source documents.
4. Parser extracts text, tables, images, OCR spans, and metadata from documents.
5. Chunker creates source-grounded chunks with stable chunk IDs and page/row offsets.
6. Embedder writes vector embeddings and metadata to PostgreSQL plus pgvector.
7. Risk scorer creates signal snapshots and updates entity risk timeline records.
8. Analyst asks a risk question or opens an entity profile.
9. LangGraph workflow retrieves evidence, reasons over changes, checks citations, and produces a risk brief.
10. Human reviewer approves, edits, or rejects high-impact outputs.
11. Observability captures traces, prompts, model calls, tool calls, costs, latency, and eval labels.

## Entity Model

The initial relational model should keep graph relationships queryable without adding a graph database.

| Entity | Purpose |
| --- | --- |
| `source_record` | Immutable raw-source metadata and content hashes. |
| `company` | Public company, manufacturer, importer, supplier, or brand owner. |
| `product` | Product, SKU, model, label, or product family. |
| `recall_event` | FDA/CPSC recall or enforcement event. |
| `filing` | SEC filing metadata and parsed sections. |
| `news_article` | GDELT/news article metadata and extracted risk mentions. |
| `disruption_event` | NOAA/weather incident or alert linked to locations and dates. |
| `document_asset` | Uploaded or downloaded file with object storage location. |
| `document_chunk` | Retrieval unit with citation coordinates and embedding. |
| `entity_mention` | Extracted mention of company, product, hazard, agency, or location. |
| `entity_relationship` | Typed edge such as `manufactures`, `imports`, `mentions`, `supplies`, `recalled_with`, `located_in`. |
| `risk_signal` | Atomic risk observation derived from evidence. |
| `risk_score_snapshot` | Time-stamped explainable aggregate risk score. |
| `agent_run` | LangGraph run state, inputs, outputs, trace IDs, and review status. |
| `eval_result` | Evaluation run metrics, fixtures, and pass/fail state. |

## Key Architectural Decisions and Tradeoffs

| Decision | Choice | Why | Tradeoff |
| --- | --- | --- | --- |
| System of record | PostgreSQL plus pgvector | One database can handle normalized records, metadata filters, full-text search, and vectors for MVP. | Graph queries may become awkward for deep path analysis. |
| Queue | Redis plus Dramatiq | Lower operational overhead than Celery for a solo MVP; enough for scheduled ingestion and parsing. | Temporal would provide stronger workflow durability later. |
| RAG framework | LlamaIndex | Strong fit for document/node/index/retriever abstractions and RAG evaluation hooks. | Avoid framework lock-in by keeping retrieval behind service interfaces. |
| Agent framework | LangGraph | State graphs, nodes/edges, persistence, durable execution, and human-in-the-loop map well to risk investigations. | Requires discipline to avoid turning every step into an agent. |
| Observability | OpenTelemetry first, Phoenix or LangSmith for LLM traces | Keeps traces portable while enabling LLM run inspection. | Running multiple tools can be noisy; start with one UI backend. |
| Multimodal | OCR and layout extraction first, visual retrieval second | Text-grounded citations are easier to evaluate in MVP. | Visual-only signals come later. |
| Risk scoring | Hybrid deterministic features plus LLM explanation | Scores remain explainable and testable. | More engineering than pure LLM classification. |
| Deployment | Docker Compose first | Fast local demo and reproducible reviewer experience. | Cloud hardening is a later milestone. |

## Non-Functional Targets

| Area | MVP target | Production-grade target |
| --- | --- | --- |
| Retrieval latency | p95 under 3 seconds for indexed demo corpus | p95 under 1.5 seconds for common entity pages |
| Risk brief latency | p95 under 30 seconds | p95 under 15 seconds with async status |
| Citation precision | >= 0.80 on golden eval set | >= 0.90 |
| Retrieval hit rate@10 | >= 0.85 | >= 0.92 |
| Ingestion reliability | Idempotent retries for public sources | Backfill, dead-letter queue, alerting |
| Upload safety | Type/size validation and malware-scan placeholder | Real scanner and sandboxed parsing |
| Observability | Trace every LLM/tool call | Dashboards, alerts, budget policies |

## Deployment Shape

### Local MVP

- Docker Compose runs PostgreSQL, Redis, MinIO, API, workers, and web app.
- Local `.env` config selects model providers.
- Seed script loads small public sample data and eval fixtures.

### Cloud Portfolio Demo

- Web: Vercel, Render, or containerized Next.js.
- API/workers: Render, Fly.io, or AWS ECS.
- Database: managed PostgreSQL with pgvector.
- Object storage: S3-compatible bucket.
- Observability: hosted Phoenix/LangSmith or OpenTelemetry collector.

## Implementation Boundaries

Do not build the graph database, advanced forecasting, ASR ingestion, enterprise auth, or large-scale crawling in the first month. Those are stretch or polish items after a reliable cited workflow exists.

