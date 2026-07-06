# Resume Positioning

## Portfolio Narrative

RecallGraph AI is a deterministic local AI engineering portfolio project for
product safety and supplier-risk intelligence. It turns recorded openFDA, CPSC,
SEC EDGAR, and uploaded-document fixtures into lineage-preserved evidence,
cited RAG answers, bounded risk-investigation workflow outputs, eval fixtures,
and redacted local traces.

Implemented facts are documented in [Portfolio Readiness](portfolio-readiness.md).
Planned stretch scope is listed separately below so resume and portfolio
language does not overclaim.

## AI Engineering JD Mapping

| Job requirement | Implemented RecallGraph AI evidence |
| --- | --- |
| Build RAG systems | Deterministic embeddings, pgvector retrieval, PostgreSQL full-text search, hybrid fusion, reranking, citation objects, bounded cited answer service. |
| Work with unstructured data | PDF/image upload validation, object storage boundary, PDF text extraction, OCR fallback contract, chunking, source coordinates, untrusted-upload metadata. |
| Use agents safely | Deterministic risk-investigation workflow with typed state, node sequence, citation audit, risk scoring, human-review routing, and trajectory tests. |
| Evaluate AI behavior | Seven versioned JSONL fixture files with 23 deterministic cases across RAG, retrieval/citation smoke, agent trajectories, entity resolution, data-source parsing, prompt injection, and risk scoring. |
| Productionize AI apps | FastAPI, Next.js, PostgreSQL/pgvector, Redis, MinIO, Alembic migrations, Docker Compose, container tests, and typed API/client boundaries. |
| Observability and LLMOps | Prompt metadata, deterministic model registry, eval history repository, redacted local trace events, and trace rendering in the analyst UI. |
| Data engineering | Fixture-backed openFDA, CPSC, SEC EDGAR, upload lineage paths, idempotent demo seed tooling, and raw/processed source metadata. |
| Security | Upload validation, prompt-injection fixtures, citation integrity checks, trace redaction, local secret scanning, dependency audits, no committed env files, and safe insufficient-evidence behavior. |
| Product sense | Analyst workspace with evidence table, citation audit, risk-score features, local trace inspection, and local-only human review controls. |

## Resume Bullets

Use these as implemented-fact bullets:

- Built RecallGraph AI, a deterministic local risk-intelligence platform using
  FastAPI, Next.js, PostgreSQL/pgvector, Redis, MinIO, Alembic, and Docker
  Compose.
- Implemented fixture-backed openFDA, CPSC, SEC EDGAR, and uploaded-document
  ingestion boundaries with raw-source metadata, idempotency keys, normalized
  records, and raw-to-processed lineage.
- Built a local RAG path with deterministic embeddings, pgvector search,
  PostgreSQL full-text retrieval, hybrid score fusion, reranking, citation
  objects, lexical citation verification, and insufficient-evidence behavior.
- Implemented a bounded risk-investigation workflow with typed state, nine
  deterministic nodes, citation-before-finalization guardrails, explainable risk
  scoring, human-review routing, and `agent_run` persistence.
- Added local LLMOps and safety scaffolding with prompt metadata, a deterministic
  model registry, redacted local traces, prompt-injection fixtures, and source
  text redaction in trace metadata.
- Maintained seven versioned eval fixture files with 23 deterministic cases
  across RAG, retrieval/citation smoke, agent trajectories, entity resolution,
  SEC parsing, prompt-injection citations, and risk scoring.
- Added a deterministic demo seed command and portfolio metadata artifact so a
  reviewer can prepare local RAG/workflow data and inspect measured fixture,
  source-system, and trace-operation counts without live API calls.
- Added a retrieval/citation smoke runner that reports 3 local RAG smoke cases,
  2 answered cases, 1 abstention, 2 supported citations, 1 prompt-injection
  citation rejection, 7 operation names, and 2 seeded embedded chunks without
  publishing uncomputed quality percentages.
- Verified the portfolio demo path with backend tests (`71 passed, 10 skipped`),
  frontend tests (`8 passed`), Playwright desktop/mobile smoke tests (`2
  passed`), containerized backend tests (`71 passed, 10 skipped`), opt-in
  database smoke tests (`10 passed`), a local secret scan with no findings,
  web dependency audit with 0 vulnerabilities, and Python dependency audit with
  no known vulnerabilities after skipping the local editable package.

## Metrics To Publish Now

| Metric | Current measured value |
| --- | --- |
| Backend pytest result | 71 passed, 10 skipped. |
| Frontend Vitest result | 8 passed. |
| Playwright smoke result | 2 passed across desktop and mobile projects. |
| Containerized backend pytest result | 71 passed, 10 skipped. |
| Opt-in database smoke result | 10 passed. |
| Eval fixture files | 7 JSONL files. |
| Eval fixture cases | 23 total cases. |
| Ingestion fixture summaries | 3 fixture files across openFDA, CPSC, and SEC EDGAR. |
| Trace operation constants | 15 named operations. |
| Demo seed command | 4 recall fixture records, 1 uploaded document fixture, and 2 upload chunks confirmed on rerun. |
| Secret scan | No findings from the local scanner. |
| Web dependency audit | 0 vulnerabilities from `npm audit --audit-level=moderate` in `apps/web`. |
| Python dependency audit | No known vulnerabilities from `pip-audit` after upgrading local `pip`; the editable local package is skipped explicitly. |
| Sample RAG local trace | 8 events from one verified local request. |
| Sample risk-investigation local trace | 19 events from one verified local request. |
| Retrieval/citation smoke | 3 RAG smoke cases, 2 answered, 1 abstained, 2 supported citations, 1 prompt-injection citation rejection, 7 operation names, and 2 seeded embedded chunks. |

Do not publish retrieval hit rate, citation precision percentage, groundedness,
latency distribution, cost per investigation, public record count, or production
SLOs until the repository measures them directly.

## Planned Stretch Scope

These are planned or architectural targets, not implemented resume claims:

- Live scheduled public API fetching and bulk backfills.
- GDELT and NOAA connectors.
- Visual document retrieval and table QA.
- Graph relationship exploration UI.
- Full LangGraph runtime/durable execution.
- Hosted model-provider calls, paid LLM judges, external telemetry exporters,
  eval dashboards, and cloud deployment.
- Production legal, regulatory, medical, financial, or safety decision support.

## Demo Script

The reviewer path is documented in [Portfolio Readiness](portfolio-readiness.md):

1. Start Compose services.
2. Seed deterministic demo data.
3. Verify API health and dependency readiness.
4. Run one cited RAG answer.
5. Run one risk investigation.
6. Inspect the analyst UI, evidence table, citation audit, risk features, trace
   panel, and local human-review controls.
7. Check eval fixture inventory, portfolio metadata, retrieval/citation smoke
   counts, secret scan, dependency audits, and deterministic fixture tests.

## Portfolio Case Study Outline

1. Problem: product and supplier risk signals are fragmented across agency
   records, filings, and documents.
2. Architecture: FastAPI, Next.js, PostgreSQL/pgvector, Redis, MinIO, migrations,
   deterministic adapters, and local traces.
3. AI loop: lineage, parsing, chunks, embeddings, hybrid retrieval, reranking,
   citation verification, bounded RAG, risk investigation, eval fixtures.
4. Safety: untrusted document handling, prompt-injection rejection, source-text
   redaction, insufficient-evidence behavior, and human review.
5. Evaluation: deterministic fixtures now, retrieval/citation benchmark metrics
   later.
6. Observability: local trace event contract, redaction, operation coverage, and
   UI trace rendering.
7. Limits: no live backfills, no paid model calls, no cloud deployment, no
   production decision automation.

## Interview Talking Points

- Why hybrid retrieval and citation verification matter more than fluent answer
  generation for this domain.
- How the system preserves raw-to-claim lineage.
- Why the risk workflow is bounded and deterministic instead of an open-ended
  chat agent.
- How prompt injection in retrieved documents is tested and rejected.
- How trace metadata avoids leaking source text, prompts, secrets, or database
  URLs.
- Why PostgreSQL/pgvector is enough for the local portfolio version before
  adding a graph database.
- Which metrics are measured now and which metrics are intentionally not claimed
  yet.
