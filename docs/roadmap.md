# Roadmap

## North Star

RecallGraph AI should prove one complete AI engineering loop:

```text
real public data -> raw lineage -> normalized records -> parsed documents -> chunks and embeddings -> hybrid retrieval -> LangGraph investigation -> cited risk brief -> eval gate -> observable trace
```

The roadmap is divided into build steps that can be executed independently. Each step has a clear output, acceptance criteria, and stop condition so the project stays shippable for one engineer.

## Phase Overview

| Phase | Timeline | Outcome |
| --- | --- | --- |
| Phase 0 | 1-2 days | Project skeleton, local stack, standards, and implementation contracts. |
| Phase 1 | Week 1 | Core backend, database, object storage, queues, and initial schemas. |
| Phase 2 | Week 2 | Public recall ingestion for openFDA and CPSC with raw-to-processed lineage. |
| Phase 3 | Week 2-3 | Upload, parsing, chunking, embeddings, and first retrieval index. |
| Phase 4 | Week 3 | Hybrid RAG, reranking, citations, and retrieval eval gates. |
| Phase 5 | Week 4 | LangGraph risk investigation workflow and cited risk brief API. |
| Phase 6 | Week 4 | Minimal Next.js analyst UI and demo workflow. |
| Phase 7 | Month 2 | SEC, GDELT, improved parsing, observability, model/prompt registry. |
| Phase 8 | Month 3 | Portfolio polish, visual retrieval, table QA, demo video, cloud deployment. |

## Step 0: Repository and Architecture Baseline

Goal: turn the documentation package into an implementation-ready repository without building business features yet.

Deliverables:

- Monorepo directory structure.
- Language/package manager decisions.
- `docker-compose.yml` placeholder or first working local stack plan.
- `.env.example`.
- Basic README quickstart updated from placeholder to concrete local commands.
- Architecture decision records for major stack choices if needed.
- Initial issue/task list derived from this roadmap.

Recommended structure:

```text
apps/
  api/
  web/
packages/
  schemas/
  prompts/
  evals/
services/
  ingestion/
  parsing/
  retrieval/
  agents/
  scoring/
infra/
  migrations/
  observability/
data/
  samples/
```

Acceptance criteria:

- A new developer can see where API, UI, workers, prompts, evals, and infrastructure will live.
- No production feature code is added before framework choices are explicit.
- The project can be initialized without secrets.

Dependencies: current docs package.

Stop condition: repository layout and local development plan are clear enough to start backend scaffolding.

## Step 1: Local Platform Foundation

Goal: create a working local backend foundation with database, object storage, and queue boundaries.

Deliverables:

- FastAPI app skeleton.
- PostgreSQL with pgvector enabled.
- Redis for worker queue.
- MinIO or S3-compatible local object storage.
- Dramatiq worker skeleton.
- Database migration tool setup.
- Health endpoints for API, database, Redis, and object storage.
- Test harness with unit and integration test split.

Initial tables:

- `source_record`
- `document_asset`
- `document_chunk`
- `company`
- `product`
- `recall_event`
- `entity_mention`
- `entity_relationship`
- `risk_signal`
- `risk_score_snapshot`
- `agent_run`
- `eval_result`

Acceptance criteria:

- `docker compose up` starts API, database, Redis, MinIO, and worker.
- Migrations run from a clean database.
- Health endpoint confirms all local dependencies.
- A smoke test can write and read one `source_record`.
- `.env.example` documents all required local values.

Dependencies: Step 0.

Stop condition: core infrastructure is stable enough for ingestion work.

## Step 2: Public Recall Ingestion

Goal: load real public recall/enforcement records with immutable raw storage and normalized tables.

Deliverables:

- openFDA enforcement connector for one initial domain, preferably device or food.
- CPSC recalls connector.
- Connector interface with source name, fetch window, pagination, rate policy, and idempotency key.
- Raw payload storage in MinIO/S3 path format.
- Normalization into `source_record`, `company`, `product`, and `recall_event`.
- Connector tests using recorded fixtures.

Acceptance criteria:

- At least 1,000 public recall/enforcement records can be loaded locally or a smaller documented sample if API quotas/data filters limit volume.
- Re-running ingestion does not duplicate records.
- Each normalized recall links back to a raw source object and source URL.
- Connector tests do not require live API calls in CI.

Dependencies: Step 1.

Stop condition: real public data exists in the local database with lineage.

## Step 3: Uploaded Document Processing

Goal: process a PDF or image into text, page artifacts, chunks, and lineage.

Deliverables:

- Upload endpoint for PDF, PNG, JPG, JPEG, and TIFF.
- File validation for type, size, and page count.
- Object storage persistence.
- Basic PDF text extraction.
- OCR fallback for scanned pages.
- Parser status model.
- Document chunk generation with page numbers and source offsets where available.

Acceptance criteria:

- One sample PDF creates a `document_asset` and multiple `document_chunk` records.
- One sample image creates OCR text and at least one chunk.
- Unsupported files are rejected safely.
- Parser failures are visible and do not crash workers.

Dependencies: Step 1.

Stop condition: uploaded documents can join public records in the retrieval corpus.

## Step 4: Embeddings and Retrieval Index

Goal: make normalized records and uploaded chunks searchable with initial semantic retrieval.

Deliverables:

- Embedding model adapter.
- Embedding metadata fields for model, version, input hash, and dimensions.
- pgvector index on `document_chunk`.
- Basic vector search API.
- PostgreSQL full-text search fields.
- Retrieval trace object capturing query, filters, candidates, and latency.

Acceptance criteria:

- A user can retrieve relevant recall/document chunks for a product or hazard query.
- Embeddings are not regenerated when input hash has not changed.
- Retrieval results include source IDs and citation metadata.

Dependencies: Steps 2 and 3.

Stop condition: semantic search works over public and uploaded evidence.

## Step 5: Hybrid RAG, Reranking, and Citations

Goal: move from search to grounded answers with measurable retrieval quality.

Deliverables:

- Hybrid retriever combining pgvector, full-text search, and metadata filters.
- Reranking over top candidates.
- Citation object format.
- Claim-to-citation verifier.
- RAG answer endpoint for bounded questions.
- Golden eval fixture format with 30-50 questions.
- Retrieval hit rate@10 and citation precision metrics.

Acceptance criteria:

- Hybrid retrieval beats vector-only baseline on the initial eval set.
- Citation precision is at least 0.80 on the MVP eval set.
- Unanswerable questions produce insufficient-evidence behavior.
- CI smoke eval runs on a small fixture subset.

Dependencies: Step 4.

Stop condition: the system can produce short cited answers with eval coverage.

## Step 6: LangGraph Risk Investigation Workflow

Goal: produce a bounded cited risk brief through a stateful workflow.

Deliverables:

- LangGraph workflow with typed state.
- Agent nodes:
  - intake
  - planning
  - retrieval
  - evidence analyst
  - risk scoring
  - citation audit
  - report writer
  - final critic
  - human review interrupt
- Scoped tool contracts.
- `agent_run` persistence.
- Agent trajectory tests.

Acceptance criteria:

- A product/company risk question returns a cited risk brief.
- The workflow cannot finalize before citation audit passes.
- High-impact or low-confidence outputs route to human review.
- Agent run stores prompt versions, model versions, tool calls, citations, and trace IDs.

Dependencies: Step 5.

Stop condition: the core "what changed and what should we review next" workflow exists.

## Step 7: Analyst UI MVP

Goal: make the project demoable without API clients.

Deliverables:

- Next.js app shell.
- Entity search page.
- Product/company detail page.
- Risk timeline.
- Evidence table with citations.
- Risk brief panel.
- Human review screen.
- Basic loading, empty, and error states.

Acceptance criteria:

- A reviewer can run the local app and complete the demo script.
- Citations open source details or source snippets.
- UI clearly separates facts, inferences, recommendations, confidence, and missing evidence.
- Desktop and mobile layouts are checked.

Dependencies: Step 6 for full workflow, Step 5 for a simpler interim UI.

Stop condition: the MVP can be shown as a coherent portfolio demo.

## Step 8: Observability and LLMOps

Goal: make behavior inspectable and cost-aware.

Deliverables:

- OpenTelemetry tracing.
- Phoenix or LangSmith integration.
- Prompt registry under `packages/prompts`.
- Model registry and fallback policy.
- Cost and token tracking.
- Latency budget instrumentation.
- Eval result history table and dashboard endpoint.

Acceptance criteria:

- Each investigation has a trace from API request through retrieval, model calls, and report output.
- Prompt/model versions are stored with each run.
- Cost per investigation is visible.
- Eval history can be compared by git SHA or prompt version.

Dependencies: Steps 5 and 6.

Stop condition: reliability can be explained with traces and metrics.

## Step 9: Month-Two Data and Quality Expansion

Goal: make the project feel production-grade rather than a narrow recall demo.

Deliverables:

- SEC EDGAR connector for selected tracked companies.
- GDELT connector for tracked entities.
- Improved entity resolution and alias handling.
- Table extraction and table QA for selected documents.
- Better risk scoring with severity, novelty, velocity, exposure, confidence, and source reliability.
- Full nightly eval suite.

Acceptance criteria:

- A seeded scenario connects recalls, filings, news, and uploaded documents.
- Risk score changes can be explained through source-backed feature changes.
- Eval metrics are stable across at least two prompt/model versions.

Dependencies: MVP stability.

Stop condition: the project can credibly support an AI engineering case study.

## Step 10: Month-Three Portfolio Polish

Goal: turn the system into a polished job-search asset.

Core deliverables for the current deterministic repository:

- Public portfolio metrics/readiness page based on measured local checks.
- Written case study.
- Demo script.
- Demo-video outline.
- Resume bullets updated with real measured outputs.
- Deployment checklist.

Stretch deliverables, only after the measured demo path is stable:

- NOAA disruption connector for selected locations.
- Visual document retrieval over page images.
- Graph relationship exploration UI.
- Demo video.
- Cloud deployment.

Acceptance criteria:

- A portfolio reviewer can understand the system in under five minutes.
- Demo path works without manual intervention.
- Metrics page uses measured local evidence and avoids unsupported production,
  cost, latency-distribution, retrieval-quality, or business-impact claims.
- Resume bullets use measured results and separate implemented facts from
  planned stretch scope.

Dependencies: Month-two system.

Stop condition: portfolio release is ready.

## Critical Path

The critical path is:

1. Step 0: repo baseline.
2. Step 1: local platform foundation.
3. Step 2: public recall ingestion.
4. Step 4: embeddings and retrieval.
5. Step 5: hybrid RAG and citations.
6. Step 6: LangGraph risk brief.
7. Step 7: analyst UI.

Step 3 can run in parallel with Step 2 after Step 1. Step 8 can begin once the first RAG endpoint exists.

## Scope Cuts

Cut in this order if time is limited:

1. NOAA connector.
2. Visual document retrieval.
3. Table QA.
4. GDELT connector.
5. SEC connector.
6. Graph exploration UI.
7. Forecasting.
8. Graph ML.
9. ASR.

Do not cut:

- Real public data.
- Raw-to-processed lineage.
- Citation-grounded output.
- Evaluation gates.
- Basic observability.
- Human review for high-impact outputs.

## Milestone Risks

| Risk | Mitigation |
| --- | --- |
| Too many data sources | Build openFDA and CPSC first; add SEC/GDELT only after the core loop works. |
| Weak RAG quality | Create eval fixtures before prompt tuning. |
| Agent workflow sprawl | Use a fixed LangGraph state machine with scoped tools. |
| Multimodal complexity | Start with OCR and text chunks; add visual retrieval after MVP. |
| Risk score appears arbitrary | Keep deterministic feature breakdowns and cited evidence links. |
| Cloud deployment consumes time | Treat Docker Compose as the MVP deployment target. |
| Portfolio story is unclear | Maintain metrics and demo script throughout implementation. |

## Next Step

The measured post-Step-10 release-preparation pass is complete for the local
portfolio release. Future work should start from a scoped request rather than
from an automatically generated next-step prompt.

The status note is in [next-step-prompt.md](next-step-prompt.md).
