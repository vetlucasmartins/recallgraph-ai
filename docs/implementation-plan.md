# Implementation Plan

## Current Phase

RecallGraph AI has completed Step 10 Month-Three Portfolio Polish and the
post-Step-10 hardening passes, including the reviewer-facing release-check
surface.

Step 1 added the first runtime backend pieces: FastAPI, environment settings, health checks, Docker Compose service boundaries, Alembic migration tooling, a PostgreSQL schema, a Dramatiq worker skeleton, and a focused API test harness. Step 2 added deterministic public recall ingestion contracts, openFDA device enforcement and CPSC fixture parsers, raw object metadata, idempotency keys, and normalized persistence into the Step 1 tables. Step 3 added a backend service boundary for uploaded PDF/image validation, raw object storage, PDF text extraction, deterministic OCR fallback behavior, chunk generation, and idempotent `upload` lineage into `source_record`, `document_asset`, and `document_chunk`. Step 4 added deterministic local embeddings, embedding persistence, pgvector retrieval, retrieval trace contracts, a PostgreSQL full-text-search boundary, retrieval indexes, and opt-in retrieval database smoke tests. Step 5 added hybrid vector/full-text retrieval, deterministic score fusion, deterministic reranking, citation contracts, lexical claim verification, a bounded cited-answer service, a `POST /rag/answer` API route, and a small RAG eval smoke fixture set. Step 6 added deterministic workflow state, node contracts, retrieval-before-analysis guardrails, citation-audit gating, placeholder evidence/risk/critic nodes, human-review routing, `agent_run` persistence, `POST /agents/risk-investigations`, and Step 6 agent trajectory fixtures. Step 7 added a Next.js analyst workspace with a typed backend API client, investigation form, workflow result view, evidence table, citation audit panel, risk-feature rendering, local-only human review controls, and mocked frontend tests. Step 8 added a deterministic local trace event contract, in-memory trace collector, redaction for secrets and source text, instrumentation across RAG and risk-investigation boundaries, a prompt metadata file, a model registry boundary, a small eval-history repository over the existing `eval_result` table, and local trace rendering in the analyst UI. Step 9 adds a deterministic SEC EDGAR company-submissions connector foundation, entity alias-resolution helpers, an explainable deterministic risk scoring service, expanded versioned eval fixtures, trace events for the new data-quality paths, and a Dockerfile fixture-copy fix for container parity. Step 10 adds `docs/portfolio-readiness.md`, updates the case-study/demo/resume material, records measured local readiness outputs, and documents the completed post-Step-10 status without expanding into unsupported production scope. The post-Step-10 hardening passes add an idempotent Compose demo seed command, deterministic portfolio metadata generation, a local secret-scan command, web and Python dependency-audit evidence, deterministic retrieval/citation smoke counts, and a release-check helper with focused tests for those release-safety surfaces.

Live scheduled public API fetching, bulk recall or SEC backfills, GDELT/NOAA connectors, table extraction/table QA, full LangGraph runtime/durable execution, production risk brief generation, broad LLM answer generation, backend human-review write actions, production eval runners, external telemetry exporters, and observability dashboards remain out of scope until later steps.

## Release Completion and Optional Future Work

The measured release-preparation checklist is now complete for the local
portfolio release. No automatic next implementation prompt remains in this
repository; future work should start from a scoped request.

Optional future work remains:

1. **Static metrics and eval history**
   - Promote deterministic eval history into a static report or dashboard artifact.
   - Keep the portfolio metadata artifact generated from local counts only.
   - Do not publish retrieval-quality percentages until the repository measures
     them directly.

2. **Month-three stretch scope**
   - Consider NOAA disruption data, visual document retrieval, and graph exploration only after the core portfolio demo is measured and stable.

## Local Development Assumptions

- Local development uses Docker Compose once Step 1 creates the stack.
- The backend is FastAPI with PostgreSQL plus pgvector as the system of record.
- Redis plus Dramatiq provides background job execution.
- MinIO or another S3-compatible service stores raw payloads and parsed artifacts.
- Next.js and TypeScript live under `apps/web`.
- Tests should not call live public APIs; use recorded fixtures and small local samples.
- `.env.example` documents variable names only. Real secrets stay in local `.env` files or platform secret stores.
- Phoenix or LangSmith can be configured later; OpenTelemetry naming should be kept portable from the start.

## Step 10 Verification State

Verified in this session:

- `apps/api/.venv/bin/python -m pytest apps/api/tests -q`: 71 passed, 10 skipped.
- `apps/api/.venv/bin/python -m ruff check apps/api/recallgraph_api apps/api/tests infra/migrations`: passed.
- `apps/api/.venv/bin/python -m recallgraph_api.demo.metadata --output docs/portfolio-metadata.json`: generated deterministic portfolio metadata.
- `docker compose run --rm api python -m recallgraph_api.evals.retrieval_citation_smoke`: measured 3 RAG smoke cases, 2 answered, 1 abstained, 2 supported citations, 1 prompt-injection citation rejection, 7 operation names, and 2 seeded embedded chunks.
- `apps/api/.venv/bin/python -m recallgraph_api.security.secret_scan . --json`: returned no findings.
- `apps/api/.venv/bin/python -m pip_audit --cache-dir /private/tmp/recallgraph-pip-audit-cache --skip-editable`: returned no known vulnerabilities after upgrading the local backend venv to `pip` 26.1.2; the local editable `recallgraph-api` package was skipped explicitly.
- `cd apps/web && npm run test`: 8 passed.
- `cd apps/web && npm audit --audit-level=moderate`: found 0 vulnerabilities.
- `cd apps/web && npm run typecheck`: passed.
- `cd apps/web && npm run build`: production build passed.
- `cd apps/web && npm run test:smoke`: mocked Playwright desktop and mobile smoke flows passed.
- `docker compose config`: valid Compose configuration.
- `docker compose build api worker`: rebuilt images with `packages/evals` copied into the API/worker image and `pip` upgraded before backend dev tooling install.
- `docker compose run --rm api alembic -c infra/migrations/alembic.ini upgrade head`: applied or confirmed migrations.
- `docker compose run --rm api python -m recallgraph_api.demo.seed --reset-local-demo-data`: reset local demo source systems, then seeded 4 recall fixture records, the sample upload fixture, 2 upload chunks, and 2 deterministic embeddings.
- `docker compose run --rm api pytest -q apps/api/tests`: 71 passed, 10 skipped.
- `docker compose run --rm -e RUN_DATABASE_SMOKE=1 api pytest -q apps/api/tests/integration`: 10 passed.
- `curl -s http://127.0.0.1:8000/health`: returned live API status.
- `curl -s http://127.0.0.1:8000/health/dependencies`: returned ready database, Redis, and object storage status.
- `POST /rag/answer` for the battery-overheating demo question: returned `status="answered"`, 1 citation, and 8 local trace events.
- `POST /agents/risk-investigations` for the battery-overheating demo question: returned `status="completed"`, 9 workflow nodes, 1 citation, and 19 local trace events.
- `wc -l packages/evals/fixtures/*.jsonl`: 7 fixture files and 23 total fixture cases.
- Local secret scan for common API keys, provider tokens, populated env files, passworded database URLs, and committed `SEC_USER_AGENT` values returned no findings.
- Python dependency-audit tooling is configured through the `apps/api`
  development extra and guarded by a focused unit test.
- `apps/api/.venv/bin/python -m recallgraph_api.release.checks --list
  --include-docker`: lists 10 local checks and 7 Docker opt-in checks while
  printing the underlying command for each check.

## Step 10 Acceptance Checks

- `docs/portfolio-readiness.md` provides a lightweight portfolio metrics and demo-readiness surface using measured local outputs only.
- The case-study material explains the problem, architecture, AI loop, safety guardrails, eval strategy, observability, and limits without production claims.
- The demo script covers local setup, backend health, one RAG answer, one risk investigation, analyst UI review, trace inspection, and eval fixture checks.
- `docker compose run --rm api python -m recallgraph_api.demo.seed --reset-local-demo-data` resets and prepares the deterministic demo data path from local fixtures only.
- `docs/portfolio-metadata.json` records deterministic local counts for fixture files, fixture cases, implemented source systems, ingestion fixture records, trace operation names, and demo seed details.
- `docs/retrieval-citation-smoke.json` records count-based retrieval/citation smoke signals from seeded local DB state only.
- `apps/api/.venv/bin/python -m recallgraph_api.security.secret_scan . --json` is the documented release-safety scan command.
- `npm audit --audit-level=moderate` in `apps/web` returned 0 vulnerabilities.
- `apps/api/.venv/bin/python -m pip_audit --cache-dir
  /private/tmp/recallgraph-pip-audit-cache --skip-editable` returned no known
  vulnerabilities after upgrading local `pip`; the editable local package is
  skipped by design.
- The API Docker image upgrades `pip` before installing backend dev tooling, and
  in-container `python -m pip_audit --cache-dir
  /tmp/recallgraph-pip-audit-cache --skip-editable` returned no known
  vulnerabilities while skipping the private local app package.
- `apps/api/.venv/bin/python -m recallgraph_api.release.checks` orchestrates the
  existing local checks transparently; `--include-docker` is required before any
  Docker/container check is appended.
- `docs/resume-positioning.md` separates implemented facts from planned stretch scope and avoids GDELT, NOAA, visual retrieval, table QA, cloud deployment, and production decisioning claims.
- Step 10 and the hardening pass did not add live public API calls, paid model calls, cloud resources, external telemetry exporters, backend write actions, or broad report generation.

## Step 9 Acceptance Checks

- `apps/api/recallgraph_api/ingestion/sec_edgar.py` defines a deterministic SEC EDGAR company-submissions connector for tracked CIKs.
- SEC request construction supports the required User-Agent header without committing a real `SEC_USER_AGENT` value.
- The recorded SEC submissions fixture parses into source-record lineage metadata plus normalized company and filing records without live SEC calls.
- `apps/api/recallgraph_api/entities/resolution.py` normalizes entity names across casing, punctuation, legal suffixes, aliases, and similar-but-distinct company names.
- `apps/api/recallgraph_api/scoring/risk.py` returns explainable severity, novelty, velocity, exposure, source-reliability, confidence, and decision-support metadata.
- The risk-investigation workflow uses the deterministic risk-quality scorer and routes high-impact, low-confidence, and low-source-reliability outputs to human review.
- New trace operations cover `ingestion.parse`, `entity_resolution.resolve`, `risk.scoring`, and `eval.fixture.validate` without logging secrets or full source text.
- `packages/evals/fixtures/entity_resolution.v1.jsonl`, `data_source_parsing.v1.jsonl`, `risk_scoring.v1.jsonl`, and `prompt_injection_citations.v1.jsonl` expand deterministic eval coverage beyond the Step 5-6 smoke fixtures.
- The analyst UI label now reflects risk score features rather than placeholder features; it does not add unsupported backend write actions.
- `apps/api/Dockerfile` copies `packages/evals` so rebuilt container tests have the same eval fixture coverage as local tests.
- GDELT/news ingestion and table extraction/QA were intentionally skipped for this step to keep SEC plus data-quality work coherent and deterministic.

## Step 8 Acceptance Checks

- `apps/api/recallgraph_api/observability/traces.py` defines a typed local trace event contract with span IDs, parent span IDs, run IDs, operation names, status, latency, error type, compact metadata, and JSON-serializable summaries.
- Trace metadata redacts secret-like fields and full-source-text fields before the event leaves the collector.
- RAG and risk-investigation FastAPI routes create route-level local trace collectors and return final trace summaries in response metadata.
- Hybrid retrieval emits local spans for `retrieval.hybrid`, `retrieval.vector_search`, `retrieval.lexical_search`, and `retrieval.hybrid_fusion`.
- Bounded RAG emits local spans for `rag.answer`, `retrieval.rerank`, and `citation.audit`.
- The risk-investigation workflow emits `risk_investigation.workflow` and `risk_investigation.node.*` spans for executed nodes.
- `packages/prompts/agents/risk_investigation.deterministic.v1.yaml` records the deterministic prompt IDs already used by workflow nodes.
- `apps/api/recallgraph_api/llmops/model_registry.py` records deterministic local model boundaries for embedding, reranking, citation verification, risk scoring, and future provider adapters.
- `apps/api/recallgraph_api/evals/history.py` adds a small repository boundary over the existing `eval_result` table without adding a dashboard.
- The analyst UI renders local trace ID, operation count, operation names, and trace errors without adding backend write actions.
- No Phoenix, LangSmith, OpenTelemetry collector, provider key, or live model API call is required for Step 8 tests.

## Step 7 Acceptance Checks

- `apps/web` is a Next.js App Router TypeScript app rather than a placeholder.
- The first screen is the analyst workspace, not a marketing landing page.
- `apps/web/lib/api.ts` defines the typed FastAPI client boundary for dependency health, risk investigations, and RAG answers.
- The API client trims unsupported empty fields, uses JSON requests, raises typed API errors, and applies a timeout with abort handling.
- The analyst form includes question input, source-system filters, optional company/product/entity filters, and bounded `top_k`/`candidate_pool_size` controls.
- The result view renders workflow status, node sequence, cited evidence, citation audit, deterministic draft/final summary state, human-review flag/reason, risk score features, latency, and trace ID.
- The evidence view exposes claim ID, source system, source record ID, document asset ID, chunk ID, page/table coordinates, supporting span, and URL.
- The human review panel separates facts, inferences, recommendations, missing evidence, and local review status.
- Human review actions are local-only UI state; no unsupported backend write action was added.
- Backend-unavailable and degraded dependency states render explicitly.
- Source spans are rendered as React text content, not injected HTML.
- Desktop and mobile layouts were checked with mocked browser flows.

## Step 6 Acceptance Checks

- FastAPI app factory and health endpoints exist under `apps/api`.
- Dependency readiness distinguishes database, Redis, and object storage from API liveness.
- Docker Compose defines PostgreSQL with pgvector, Redis, MinIO, API, and worker services.
- Alembic migration creates the Step 1 tables from a clean database.
- The API test harness includes settings validation, health behavior, connector contracts, fixture parsing, idempotency behavior, and database smoke paths for `source_record`, recall ingestion, and uploaded document processing.
- The connector contract captures source name, source system, fetch window, pagination cursor, rate policy, raw payload metadata, idempotency key, and normalized records.
- openFDA device enforcement and CPSC recall records normalize into `source_record`, `company`, `product`, and `recall_event`.
- Re-running the fixture-backed persistence path does not duplicate normalized records.
- The document processing contract captures accepted file type, original file name, byte size, content hash, object URI, validation result, parser status, extracted page text, and normalized chunks.
- Uploaded PDF/image processing validates PDF, PNG, JPG, JPEG, and TIFF inputs against MVP limits.
- A generated local PDF fixture extracts page text and creates deterministic chunks.
- Image uploads use a deterministic OCR stub boundary with explicit future-adapter metadata.
- Re-running the document persistence path does not duplicate upload lineage or chunks.
- The retrieval package defines an embedding adapter contract with model name, model version, dimension, input text, normalized input hash, vector output, status, and error fields.
- The deterministic local embedding adapter is stable in tests and does not call external model APIs.
- Embedding persistence writes vectors and metadata onto existing `document_chunk` rows.
- Re-running embedding generation skips unchanged chunks when model, version, input hash, and dimension match.
- The retrieval repository searches `document_chunk` with pgvector cosine distance and returns source IDs, document IDs, page numbers, scores, distances, and citation metadata.
- Retrieval traces capture query, filters, embedding model/version, candidate count, returned count, latency, and returned chunk IDs.
- Migration `0002_retrieval_indexes` adds a pgvector HNSW index and full-text expression index without changing document chunk ownership.
- `DocumentChunkRetrievalRepository.search_by_lexical` uses PostgreSQL full-text search over `document_chunk.text_content` with the same source-system, source-record, and document filters as vector retrieval.
- Hybrid retrieval fuses vector and lexical candidates with transparent weights, preserves vector distance/score and lexical rank/score, and deduplicates by chunk ID.
- Deterministic reranking returns rank, score, model metadata, and explicit local features without external model calls.
- Citation contracts include claim ID, source system, source record, document asset, chunk, page, table/row coordinates, source URL, retrieved timestamp, and supporting span.
- The lexical verifier supports grounded claim/span pairs and rejects unsupported or prompt-injection-tainted retrieved text.
- The bounded RAG answer service retrieves, reranks, selects cited evidence, verifies the citation, returns a short deterministic answer, or abstains with insufficient evidence.
- Step 5 traces include original query, lexical query, filters, vector candidates, lexical candidates, fused candidates, reranked candidates, citations, verifier result, and latency.
- `packages/evals/fixtures/rag_questions.v1.jsonl` provides a small deterministic fixture set with cited-answer, insufficient-evidence, and prompt-injection cases.
- `apps/api/recallgraph_api/agents/risk_investigation.py` defines typed workflow state and deterministic node contracts for intake, planning, retrieval, evidence analysis, risk scoring placeholder, citation audit, report draft placeholder, final critic placeholder, and human-review routing.
- Evidence analysis raises a guardrail error if retrieval has not run first.
- Citation audit must pass before report draft or final critic nodes run.
- Unsupported citations, absent evidence, or prompt-injection-tainted verifier results return insufficient-evidence state instead of a final report.
- High-impact questions and low-confidence verifier overlap route to human review.
- Retrieved source text is marked as untrusted evidence data and never becomes workflow instructions.
- `AgentRunRepository` persists workflow name, status, input payload, output payload, trace ID, prompt/model/tool metadata, and completion timestamp into the existing `agent_run` table.
- `POST /agents/risk-investigations` exposes the bounded Step 6 workflow with question, source filters, optional company/product/entity filters, workflow status, cited evidence bundle, citation audit result, human-review flag, and deterministic draft/final summary behavior.
- Step 6 trace payloads include run ID, workflow name, node sequence, retrieval query, retrieved/reranked chunk IDs, citations, citation audit status, risk score features, human review reason, and latency.
- `packages/evals/fixtures/agent_trajectories.v1.jsonl` provides three deterministic trajectory fixtures, including human-review and insufficient-evidence cases.
- `.env.example` documents local variable names without populated environment files.

## Explicit Non-Goals

- No live public API calls in tests.
- No scheduled ingestion worker or bulk public-record backfill yet.
- No full LangGraph runtime/durable execution, broad LLM answer generation, production report writer, or real OCR/model API calls yet.
- No committed secrets or populated `.env` files.
- No cloud deployment or third-party resource changes.
- No backend persistence for human review decisions yet.
- No entity search/detail backend is invented in the frontend.
