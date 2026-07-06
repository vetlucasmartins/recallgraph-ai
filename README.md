# RecallGraph AI

RecallGraph AI is a multimodal AI risk-intelligence platform for product safety, recalls, supplier exposure, and regulatory signals.

It is designed to answer:

> Which products, suppliers, or companies are becoming risky, why, what changed, and what should we do next?

This is not a chatbot wrapper. The project is scoped as a portfolio-grade AI engineering system that demonstrates production patterns across RAG, document processing, agent orchestration, evaluation, observability, and LLMOps. The current implementation is deterministic and local-first; unsupported production, cloud, live-backfill, and paid-model claims are separated from implemented facts.

## Architecture Summary

RecallGraph AI is organized around a traceable evidence store for public safety,
recall, regulatory, market, and disruption signals. The current local
implementation uses FastAPI, PostgreSQL/pgvector, deterministic retrieval,
citation verification, and a bounded risk-investigation workflow. The broader
architecture keeps LlamaIndex, LangGraph, multimodal retrieval, external
telemetry, and hosted model adapters as explicit future integration boundaries
rather than claimed live dependencies.

The MVP keeps the system shippable for one engineer:

- Next.js and TypeScript for the analyst UI.
- FastAPI for APIs and orchestration boundaries.
- PostgreSQL plus pgvector for relational data, vector search, and lineage.
- MinIO or S3-compatible storage for raw files and parsed artifacts.
- Redis plus Dramatiq for background ingestion and document processing.
- LlamaIndex for ingestion, chunking, indexing, retrieval, reranking, and answer synthesis.
- LangGraph for stateful multi-agent workflows.
- Ragas, DeepEval, and pytest for evaluation gates.
- OpenTelemetry plus Phoenix or LangSmith for tracing and run review.

## Real-World Problem

Product, compliance, sourcing, and legal teams often receive risk signals from disconnected systems: recall feeds, supplier documents, financial filings, customer incidents, weather disruptions, news events, and internal PDFs. The hard problem is not only finding documents. It is explaining how signals connect across entities and time.

RecallGraph AI treats risk intelligence as an evidence graph:

- A recalled product can link to a manufacturer, importer, supplier, SKU, product class, hazard, geography, and remediation action.
- A supplier can link to SEC disclosures, adverse events, sanctions-like news, weather disruption zones, and repeated quality failures.
- A risk score must be explainable through citations, deltas, confidence, and missing-evidence warnings.

## Target Capabilities

These are the intended system capabilities. The implemented status and measured
local checks are summarized in [Portfolio Readiness](docs/portfolio-readiness.md).

- Public-data ingestion for openFDA enforcement reports, CPSC recalls, SEC EDGAR filings, GDELT/news signals, NOAA alerts or incident data, and uploaded documents.
- Entity extraction and normalization for companies, products, product categories, hazards, locations, dates, agencies, and remediation actions.
- Multimodal document processing for PDFs, labels, invoices, scanned pages, tables, and images.
- Hybrid RAG over text, metadata, tables, and visual document pages.
- Risk-signal timeline showing what changed, when, and which source introduced the change.
- LangGraph risk-investigation workflow with dedicated retrieval, evidence, risk scoring, regulatory, graph, and report agents.
- Citation-grounded answers with explicit confidence and abstention behavior.
- Regression eval suite for retrieval quality, citation precision, hallucination resistance, and agent trajectory correctness.
- Observability for prompts, model calls, costs, latency, tool calls, traces, and eval runs.

## AI Engineering Skills Demonstrated

| Skill area | How RecallGraph AI demonstrates it |
| --- | --- |
| RAG systems | Deterministic embeddings, pgvector search, PostgreSQL full-text search, hybrid fusion, reranking, citation objects, and bounded cited answers. |
| Document processing | Upload validation, object-storage URI boundaries, PDF text extraction, deterministic OCR fallback behavior, chunks, offsets, and untrusted-upload metadata. |
| Agent workflow | Bounded deterministic risk-investigation state, node sequence, citation audit, risk scoring, human-review routing, and trajectory tests. |
| LLMOps | Prompt metadata, deterministic model registry, eval-history repository, redacted local traces, and provider-adapter boundaries for future hosted models. |
| Evaluation | Pytest-backed deterministic fixtures for RAG, agent trajectories, prompt injection, entity resolution, SEC parsing, and risk scoring. |
| Data engineering | Fixture-backed openFDA, CPSC, SEC EDGAR, and upload paths with raw/processed lineage and idempotency keys. |
| Entity intelligence | Company/product normalization, alias resolution, similar-but-distinct entity handling, and explainable risk-score features. |
| Product engineering | Next.js analyst workspace, typed API client, evidence table, citation audit, risk features, trace panel, and local-only human review controls. |
| Security | Secret-handling conventions, upload validation, prompt-injection checks, citation integrity, trace redaction, and safe insufficient-evidence behavior. |

## Hugging Face Task Mapping

The architecture maps to practical Hugging Face task categories from the public task taxonomy at https://huggingface.co/tasks. Some rows are implemented locally through deterministic boundaries, while visual retrieval, table QA, forecasting, graph ML, and ASR remain planned or stretch scope.

| Task category | RecallGraph AI use |
| --- | --- |
| Document Question Answering | Ask grounded questions over recalls, filings, labels, invoices, and PDFs. |
| Visual Document Retrieval | Retrieve scanned pages, labels, invoices, and packaging images by visual and semantic similarity. |
| Image-to-Text | OCR and image caption extraction for uploaded labels or scanned documents. |
| Image-Text-to-Text | Multimodal reasoning over page images plus extracted text. |
| Text Classification | Classify hazards, recall severity, remediation status, and disclosure type. |
| Zero-Shot Classification | Bootstrap taxonomy labels for new product categories or unseen hazard classes. |
| Token Classification | Extract entities such as company names, products, lot numbers, dates, agencies, and locations. |
| Summarization | Produce evidence summaries, filing summaries, recall briefs, and change summaries. |
| Sentence Similarity | Match similar hazards, products, company aliases, and incident descriptions. |
| Text Ranking | Rerank retrieved chunks and source documents for evidence relevance. |
| Table Question Answering | Query financial tables, recall tables, and incident counts from filings or PDFs. |
| Time Series Forecasting | Forecast risk-signal volume or supplier risk trend as a stretch feature. |
| Graph Machine Learning | Rank connected product-company-supplier risk paths as a stretch feature. |
| Automatic Speech Recognition | Optional stretch scope for voice notes or call-center incident clips. |

## Proposed Repository Structure

```text
recallgraph-ai/
  README.md
  docs/
    architecture.md
    rag-pipeline.md
    agents.md
    data-sources.md
    evaluation.md
    llmops.md
    security-and-risk.md
    roadmap.md
    resume-positioning.md
  apps/
    web/                       # Next.js analyst UI
    api/                       # FastAPI service
  packages/
    schemas/                   # Shared Pydantic/TypeScript schemas
    prompts/                   # Versioned prompt templates and model policies
    evals/                     # Golden sets, pytest evals, Ragas/DeepEval configs
  services/
    ingestion/                 # Public API connectors and scheduling
    parsing/                   # OCR, PDF parsing, table extraction
    retrieval/                 # LlamaIndex index and retriever adapters
    agents/                    # LangGraph workflows and tool contracts
    scoring/                   # Risk signal aggregation and scoring
  infra/
    docker-compose.yml
    migrations/
    observability/
  data/
    samples/                   # Small public demo samples only
    evals/                     # Versioned non-sensitive eval fixtures
```

The first implementation should create only the directories needed by the active milestone.

## Documentation Map

- [Architecture](docs/architecture.md): system boundaries, C4-style context/container views, data flow, diagrams, and tradeoffs.
- [RAG Pipeline](docs/rag-pipeline.md): ingestion, parsing, chunking, embeddings, retrieval, reranking, citations, and failure modes.
- [Agents](docs/agents.md): LangGraph workflow design, agent roles, tool access, state, guardrails, and human review points.
- [Data Sources](docs/data-sources.md): public APIs, schema plan, refresh cadence, rate assumptions, raw/processed storage, and lineage.
- [Evaluation](docs/evaluation.md): RAG evals, agent trajectory evals, hallucination checks, citation precision, CI gates, and regression data.
- [LLMOps](docs/llmops.md): prompt versions, model fallback, cost tracking, latency budgets, tracing, monitoring, and deployment lifecycle.
- [Security and Risk](docs/security-and-risk.md): API keys, prompt injection, upload risks, privacy, citation integrity, and safe failures.
- [Roadmap](docs/roadmap.md): 1-month MVP, 2-month production-grade version, 3-month portfolio polish, stretch scope, and scope cuts.
- [Portfolio Readiness](docs/portfolio-readiness.md): Step 10 metrics surface, demo script, case study, and release checklist.
- [Portfolio Metadata](docs/portfolio-metadata.json): deterministic local counts for fixtures, source systems, trace operations, and the demo seed path.
- [Retrieval/Citation Smoke](docs/retrieval-citation-smoke.json): deterministic local RAG/citation smoke counts from the seeded demo database.
- [Next Step Status](docs/next-step-prompt.md): completion note for the measured release-preparation prompt loop.
- [Publishing Checklist](docs/publishing-checklist.md): GitHub-first publication checklist, Hugging Face Spaces path, and local artifact cleanup guidance.
- [Resume Positioning](docs/resume-positioning.md): job-description mapping, resume bullets, metrics, demo script, and portfolio narrative.

## Publication Target

Use GitHub as the primary portfolio surface for this project. It best shows the
monorepo, tests, deterministic fixtures, security posture, release-check helper,
and documentation. Hugging Face Spaces is a good optional demo surface later,
but this repository is not a single-container Space yet because the full demo
uses PostgreSQL/pgvector, Redis, MinIO, backend, and web services through Docker
Compose.

Before publishing, run:

```bash
apps/api/.venv/bin/python -m recallgraph_api.release.checks --include-docker
apps/api/.venv/bin/python -m recallgraph_api.security.secret_scan . --json
```

Then publish through Git rather than uploading the working directory manually,
so ignored local artifacts such as `node_modules`, `.next`, `.venv`,
`__pycache__`, and `.egg-info` are not included.

## License

RecallGraph AI is prepared for publication under the Apache License 2.0. See
[LICENSE](LICENSE). The backend and frontend package metadata are aligned to
`Apache-2.0` so GitHub, package tooling, and reviewers read the same license
signal.

## Current Status

Step 10, Month-Three Portfolio Polish, and the post-Step-10 release-prep
passes are now implemented as evidence-based portfolio layers over the Step 1-9
deterministic local system. They add a measured portfolio-readiness surface,
demo script, case-study material, resume positioning, deterministic demo seed
tooling, local portfolio metadata, a secret-scan command, web dependency-audit
evidence, Python dependency-audit evidence, a retrieval/citation smoke metric
artifact, and a release-check command surface without adding unsupported live
API calls, paid model calls, cloud resources, or production decisioning claims.

Current status:

- Monorepo boundaries exist for `apps`, `packages`, `services`, `infra`, and `data`.
- Placeholder READMEs mark intended ownership for API, web, schemas, prompts, evals, ingestion, parsing, retrieval, agents, scoring, migrations, observability, and sample data.
- `.env.example` lists required non-secret environment variable names.
- `apps/api` contains a FastAPI package with an app factory, liveness endpoint, dependency readiness endpoint, environment settings, and a Dramatiq worker skeleton.
- `infra/migrations` contains Alembic configuration and the initial PostgreSQL schema for Step 1 tables.
- `docker-compose.yml` defines PostgreSQL with pgvector, Redis, MinIO, API, and worker services.
- The API test harness includes settings tests, health endpoint tests, and an opt-in database smoke test for `source_record`.
- `apps/api/recallgraph_api/ingestion` defines the Step 2 connector contract, raw metadata model, deterministic content hashing, idempotency key generation, and normalized recall record shape.
- openFDA device enforcement and CPSC recall connectors parse recorded JSON fixtures without calling live public APIs in tests.
- The ingestion persistence repository writes idempotently into `source_record`, `company`, `product`, and `recall_event` while preserving raw object references suitable for MinIO/S3.
- The API test harness now includes connector contract tests, fixture parsing tests, idempotency tests, and an opt-in database smoke path for recall ingestion.
- `apps/api/recallgraph_api/documents` defines the Step 3 service boundary for uploaded PDF and image processing.
- Upload validation accepts PDF, PNG, JPG, JPEG, and TIFF with MVP size and page/image-count constraints.
- Document processing computes stable content hashes and `s3://` raw-object URIs, stores raw bytes through an object-store boundary, extracts text from a generated PDF fixture, and routes image/scanned-PDF behavior through a deterministic OCR stub.
- Document chunks are generated with stable chunk keys, page numbers, source offsets where available, and untrusted-upload metadata.
- SQLAlchemy models now expose `document_asset` and `document_chunk`; the document persistence repository writes idempotent `source_record` lineage with `source_system="upload"`, `document_asset`, and `document_chunk` rows.
- The API test harness includes document validation, object URI, PDF parsing, OCR fallback, chunking, and opt-in document database persistence tests.
- `apps/api/recallgraph_api/retrieval` defines deterministic local embedding, embedding persistence, pgvector retrieval, retrieval trace, and full-text-search boundary contracts.
- The deterministic local embedding adapter records model name, model version, embedding dimension, normalized input hash, status, and deterministic vector output without external model calls.
- Document chunk embedding persistence writes to the existing pgvector column and skips unchanged chunks when model, version, dimension, and input hash are unchanged.
- A pgvector-backed retrieval repository returns chunk, source record, document asset, page, distance, score, and citation metadata with optional source-system/source-record/document filters.
- The retrieval repository also exposes a PostgreSQL full-text search path over `document_chunk.text_content`, using the Step 4 expression index and the same source/document filters.
- Alembic migration `0002_retrieval_indexes` adds a pgvector HNSW index and PostgreSQL full-text expression index over `document_chunk`.
- The API test harness now includes retrieval unit tests and opt-in database smoke tests for embedding persistence and vector retrieval ordering.
- `apps/api/recallgraph_api/retrieval/hybrid.py` combines vector and lexical candidates with deterministic weighted score fusion, rank preservation, and chunk ID deduplication.
- `apps/api/recallgraph_api/retrieval/reranking.py` adds a deterministic reranker boundary with local lexical-overlap, hybrid-score, and citation-lineage features.
- `apps/api/recallgraph_api/retrieval/citations.py` defines serializable citation objects and a deterministic lexical verifier that rejects unsupported claims and prompt-injection text in retrieved sources.
- `apps/api/recallgraph_api/retrieval/rag.py` provides a bounded cited-answer service that retrieves, reranks, selects source spans, verifies citations, and abstains when evidence is insufficient.
- `POST /rag/answer` exposes the bounded deterministic RAG path without external model calls or broad answer generation.
- `packages/evals/fixtures/rag_questions.v1.jsonl` contains a small deterministic RAG smoke fixture set, including insufficient-evidence and prompt-injection cases.
- `apps/api/recallgraph_api/evals/retrieval_citation_smoke.py` adds a deterministic local smoke metric runner over the seeded upload chunks, bounded RAG service, and citation verifier.
- `docs/retrieval-citation-smoke.json` records count-based local demo-readiness signals: 3 RAG smoke cases, 2 answered, 1 abstained, 2 supported citations, 1 prompt-injection citation rejection, 7 operation names, and 2 seeded embedded chunks.
- `apps/api/recallgraph_api/agents` defines the Step 6 deterministic risk-investigation workflow foundation with typed state, node contracts, retrieval-before-analysis guardrails, citation audit gating, explainable risk scoring, final critic checks, and human-review routing.
- The workflow reuses the Step 5 bounded RAG service and deterministic citation verifier; retrieved source text is carried only as untrusted evidence data.
- SQLAlchemy now maps the existing `agent_run` table, and `AgentRunRepository` persists workflow status, input/output payloads, trace IDs, prompt/model/tool metadata, and completion timestamps.
- `POST /agents/risk-investigations` starts a bounded risk investigation with question, source filters, optional company/product/entity filters, workflow status, cited evidence, citation audit, human-review flag, and deterministic draft summary or insufficient-evidence response.
- `packages/evals/fixtures/agent_trajectories.v1.jsonl` contains Step 6 trajectory smoke fixtures, including human-review and insufficient-evidence cases.
- `apps/web` contains a Next.js and TypeScript analyst workspace as the first screen, not a marketing landing page.
- The web app has a typed FastAPI client boundary for dependency health, `POST /agents/risk-investigations`, and `POST /rag/answer`, with request timeout and error handling.
- The analyst form supports question, source-system filters, optional company/product/entity filters, and bounded retrieval controls.
- The result view renders workflow status, node sequence, cited evidence, citation audit, deterministic summaries, human-review routing, risk score features, latency, and trace ID.
- The evidence table exposes claim ID, source system, source record, document asset, chunk, page/table coordinates, supporting span, and source URL, with a mobile card layout.
- The human review panel keeps local-only approve, reject, request-more-evidence, and reset state while separating facts, inferences, recommendations, and missing evidence.
- The frontend test harness includes Vitest API/client and component tests plus a mocked Playwright smoke flow for desktop and mobile.
- `apps/api/recallgraph_api/observability` defines a typed local trace event contract, in-memory collector, span/run identifiers, operation names, latency/status/error fields, and redaction for secrets and source-text-like payloads.
- Backend RAG and risk-investigation routes now return compact local trace summaries, and existing retrieval, hybrid fusion, reranking, citation audit, RAG answer, workflow, and workflow-node boundaries emit deterministic trace events without external telemetry calls.
- `apps/api/recallgraph_api/llmops/model_registry.py` centralizes deterministic local model entries for embeddings, reranking, citation verification, risk scoring, and future provider adapters.
- `packages/prompts/agents/risk_investigation.deterministic.v1.yaml` records the deterministic prompt IDs and versions referenced by workflow nodes.
- `apps/api/recallgraph_api/evals/history.py` adds a small repository boundary over the existing `eval_result` table for future eval history comparison.
- The analyst UI renders trace ID, operation count, operation names, and local trace errors without adding backend write actions.
- `apps/api/recallgraph_api/ingestion/sec_edgar.py` adds a deterministic SEC EDGAR company-submissions connector foundation for tracked CIKs, with fair-access User-Agent support in request headers, recorded fixture parsing, `source_record` lineage metadata, and normalized company/filing records without live SEC calls in tests.
- `apps/api/recallgraph_api/entities/resolution.py` adds deterministic company/product-name normalization and alias resolution for casing, punctuation, legal suffixes, aliases, and similar-but-distinct entities.
- `apps/api/recallgraph_api/scoring/risk.py` replaces the Step 6 placeholder risk score with an explainable deterministic scorer for severity, novelty, velocity, exposure, confidence, and source reliability; workflow human-review routing now also catches low-reliability source-only outputs.
- `packages/evals/fixtures` now includes Step 9 fixtures for entity resolution, SEC data-source parsing, risk scoring, and prompt-injection/citation cases.
- New local trace operations cover ingestion parsing, entity resolution, risk scoring, and eval fixture validation while preserving redaction of secrets and source text.
- The API Docker image now copies `packages/evals` so containerized backend tests see the same deterministic fixtures as local tests, and upgrades `pip` before installing backend dev tooling.
- `apps/api/recallgraph_api/demo/seed.py` adds an idempotent local demo seed command, with an explicit local reset flag, that loads recorded openFDA and CPSC fixtures, processes the sample upload PDF, and embeds the resulting upload chunks without live API calls.
- `apps/api/recallgraph_api/demo/metadata.py` generates [Portfolio Metadata](docs/portfolio-metadata.json) from deterministic local fixture counts, implemented source systems, trace operation names, and demo seed details.
- `apps/api/recallgraph_api/security/secret_scan.py` adds a local secret-scan command for common API key shapes, provider tokens, populated env files, passworded database URLs, and committed `SEC_USER_AGENT` values.
- `apps/api/recallgraph_api/release/checks.py` adds a small release-check command surface that prints each underlying local command, stops on the first failure, and keeps Docker/container checks behind an explicit `--include-docker` flag.
- `.gitignore` excludes local env files, caches, dependency folders, local data, logs, and generated artifacts.
- [Portfolio Readiness](docs/portfolio-readiness.md) summarizes measured local readiness, eval fixture inventory, a verified demo script, case-study material, and a release checklist.
- [Resume Positioning](docs/resume-positioning.md) now separates implemented facts from planned stretch scope and uses only measured local outputs.
- [Implementation Plan](docs/implementation-plan.md) summarizes the active phase, next steps, assumptions, acceptance checks, and non-goals.

Not implemented yet:

- Live scheduled public API fetching, bulk recall or SEC backfills, live SEC/GDELT/NOAA calls, table extraction/table QA, full LangGraph runtime/durable execution, production eval runners beyond deterministic fixture validation/smoke/history storage, broad LLM answer generation, production risk brief generation, backend human-review write actions, external telemetry exporters, and observability dashboards.

## Local Backend Quickstart

Verified local checks from Steps 1 through 10:

```bash
cd apps/api
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
cd ../..
apps/api/.venv/bin/python -m pytest apps/api/tests/unit/test_document_processing.py -q
apps/api/.venv/bin/python -m pytest apps/api/tests/unit/test_retrieval.py -q
apps/api/.venv/bin/python -m pytest apps/api/tests/unit/test_hybrid_rag.py -q
apps/api/.venv/bin/python -m pytest apps/api/tests/unit/test_risk_investigation_workflow.py -q
apps/api/.venv/bin/python -m pytest apps/api/tests/unit/test_observability.py -q
apps/api/.venv/bin/python -m pytest apps/api/tests/unit/test_ingestion_connectors.py apps/api/tests/unit/test_entity_resolution.py apps/api/tests/unit/test_risk_scoring.py apps/api/tests/unit/test_eval_fixtures.py -q
apps/api/.venv/bin/python -m pytest apps/api/tests -q
apps/api/.venv/bin/python -m ruff check apps/api/recallgraph_api apps/api/tests infra/migrations
apps/api/.venv/bin/python -m recallgraph_api.demo.metadata --output docs/portfolio-metadata.json
apps/api/.venv/bin/python -m recallgraph_api.security.secret_scan . --json
apps/api/.venv/bin/python -m pip_audit --cache-dir /tmp/recallgraph-pip-audit-cache --skip-editable
apps/api/.venv/bin/python -m alembic -c infra/migrations/alembic.ini upgrade head --sql
```

From the repository root:

```bash
docker compose config
docker compose up --build -d api worker
docker compose build api worker
docker compose run --rm api alembic -c infra/migrations/alembic.ini upgrade head
docker compose run --rm api python -m recallgraph_api.demo.seed --reset-local-demo-data
docker compose run --rm api python -m recallgraph_api.evals.retrieval_citation_smoke
docker compose run --rm api pytest -q apps/api/tests
docker compose run --rm -e RUN_DATABASE_SMOKE=1 api pytest -q apps/api/tests/integration
curl -s http://127.0.0.1:8000/health
curl -s http://127.0.0.1:8000/health/dependencies
curl -s -X POST http://127.0.0.1:8000/rag/answer \
  -H 'Content-Type: application/json' \
  -d '{"question":"What was the battery overheating hazard?","source_systems":["upload"],"top_k":1,"candidate_pool_size":5}'
curl -s -X POST http://127.0.0.1:8000/agents/risk-investigations \
  -H 'Content-Type: application/json' \
  -d '{"question":"What changed for the battery overheating issue?","source_systems":["upload"],"top_k":1}'
```

From the web app directory:

```bash
cd apps/web
npm install
npm audit --audit-level=moderate
npm run test
npm run typecheck
npm run build
npm run test:smoke
npm run dev -- --hostname 127.0.0.1 --port 3000
```

From the repository root, after installing the backend `dev` extra and web
dependencies, the release-check helper can list or orchestrate the existing
checks without hiding the underlying commands:

```bash
apps/api/.venv/bin/python -m recallgraph_api.release.checks --list
apps/api/.venv/bin/python -m recallgraph_api.release.checks
apps/api/.venv/bin/python -m recallgraph_api.release.checks --include-docker
```

The default release-check run is local. `--include-docker` appends Compose
configuration, container build, migration, demo seed, retrieval/citation smoke,
container backend test, and database smoke commands.

The web app defaults to `http://127.0.0.1:8000` for the FastAPI backend.
Set `NEXT_PUBLIC_RECALLGRAPH_API_URL` to point at another local or deployed API:

```bash
NEXT_PUBLIC_RECALLGRAPH_API_URL=http://127.0.0.1:8000 npm run dev -- --hostname 127.0.0.1 --port 3000
```

Useful local service URLs after `docker compose up --build -d`:

- API: `http://127.0.0.1:8000`
- Web: `http://127.0.0.1:3000`
- MinIO API: `http://127.0.0.1:9000`
- MinIO console: `http://127.0.0.1:9001`

Current local demo acceptance requires:

- Fixture-backed openFDA, CPSC, SEC EDGAR, and uploaded-document paths running locally without live API calls in tests.
- One uploaded PDF or image processed into parsed text or deterministic OCR fallback text, chunks, lineage, and citations.
- Hybrid retrieval with reranking over public and uploaded evidence.
- A bounded deterministic risk-investigation workflow producing a cited risk summary or an insufficient-evidence response.
- The idempotent demo seed command can prepare a clean Compose database with recorded openFDA/CPSC rows, the sample upload fixture, and deterministic embeddings before the RAG and investigation calls.
- Deterministic eval fixtures and tests with measured outputs listed in [Portfolio Readiness](docs/portfolio-readiness.md).
- The retrieval/citation smoke runner can report answered/abstained fixture counts, supported citation counts, prompt-injection rejection counts, operation names, and seeded chunk counts from local state.
- Release checks include local secret scanning, `apps/web` dependency auditing,
  and backend `pip-audit` dependency auditing with the local editable package
  skipped explicitly.

## Portfolio Positioning

RecallGraph AI is positioned for AI engineering roles that expect more than prompt demos. It shows the ability to design, build, evaluate, and operate a deterministic local AI system with public/upload fixtures, source lineage, citation checks, bounded workflow state, local traces, and a reviewer-facing analyst UI.

Implemented portfolio proof points:

- "Built a deterministic local risk-intelligence platform over recorded openFDA, CPSC, SEC EDGAR, and uploaded-document fixtures."
- "Implemented hybrid retrieval, deterministic reranking, citation objects, lexical citation verification, and insufficient-evidence behavior."
- "Added a local retrieval/citation smoke runner that reports counted answered/abstained cases, supported citations, prompt-injection rejection, operation names, and seeded embedded chunks."
- "Designed a bounded risk-investigation workflow with typed state, citation audit, risk scoring, human-review routing, and trajectory tests."
- "Instrumented local RAG and workflow paths with prompt/model metadata and redacted trace summaries."

Planned stretch proof points, including GDELT, NOAA, visual retrieval, table QA,
external telemetry, cloud deployment, retrieval-quality percentages, latency
distributions, and cost metrics, should not be used until they are implemented
and measured.

## Assumptions

- The first version is single-tenant and runs locally with Docker Compose.
- Public data is enough for the demo; no private customer data is required.
- PostgreSQL plus pgvector is sufficient for MVP retrieval and graph-adjacent relationship queries.
- A commercial multimodal LLM may be used as a fallback when open models underperform, but the architecture should keep provider boundaries explicit.
- Risk scores are decision-support signals, not legal, medical, financial, or regulatory advice.

## Open Questions

- Which product domain should anchor the demo: medical devices, consumer products, food, drugs, or electronics?
- Should the MVP optimize for uploaded supplier documents or public-data intelligence first?
- Which observability backend should be the default: Phoenix, LangSmith, or OpenTelemetry-only?
- Should the risk graph remain relational in PostgreSQL for MVP or add a graph database after the portfolio demo is stable?
- What commercial model providers, if any, are acceptable for the deployed demo?
