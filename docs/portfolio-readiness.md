# Portfolio Readiness

## Purpose

This page is the Step 10 portfolio surface for RecallGraph AI. It turns the
implemented local system into a reviewer-readable case study without claiming
production readiness, live public-data backfills, paid model calls, cloud
deployment, or measured metrics that do not exist yet.

RecallGraph AI currently demonstrates a deterministic local AI engineering loop:

```text
recorded public/upload fixtures -> raw lineage -> processed records -> chunks and embeddings -> hybrid retrieval -> cited RAG answer -> bounded risk investigation -> eval fixtures -> redacted local trace
```

## Implemented Scope

Implemented and verified locally:

- FastAPI backend, PostgreSQL/pgvector, Redis, MinIO, Alembic, Docker Compose,
  and a Dramatiq worker boundary.
- Deterministic fixture-backed parsers for openFDA device enforcement, CPSC
  recalls, and SEC EDGAR company submissions.
- Uploaded PDF/image validation, object-storage URI construction, PDF text
  extraction, deterministic OCR fallback behavior, document chunking, and
  idempotent upload lineage.
- Deterministic local embeddings, pgvector retrieval, PostgreSQL full-text
  retrieval, hybrid score fusion, deterministic reranking, citation objects,
  lexical citation verification, and bounded cited answers.
- A deterministic risk-investigation workflow with typed state, node sequence,
  citation-before-finalization guardrails, risk scoring, human-review routing,
  `agent_run` persistence, and `POST /agents/risk-investigations`.
- Next.js analyst workspace with typed API client, evidence table, citation
  audit panel, risk-score feature rendering, redacted local trace panel, and
  local-only human review controls.
- Local LLMOps scaffolding: prompt metadata, deterministic model registry, eval
  history repository, redacted local trace events, and eval fixtures.
- Idempotent demo seed tooling that loads recorded openFDA/CPSC fixtures,
  processes the sample upload PDF, and embeds upload chunks from local fixtures
  only.
- Deterministic portfolio metadata in `docs/portfolio-metadata.json` and a
  local secret-scan command for release checks.
- Deterministic retrieval/citation smoke metrics in
  `docs/retrieval-citation-smoke.json`, generated from seeded local DB state.
- A release-check helper that lists and runs the existing local release checks
  transparently, with Docker/container checks available only through
  `--include-docker`.

Not implemented:

- Live scheduled public API fetching or bulk openFDA/CPSC/SEC backfills.
- GDELT or NOAA connectors.
- Visual document retrieval, table extraction/table QA, graph exploration UI,
  broad LLM answer generation, paid judge calls, or hosted model-provider calls.
- Backend persistence for human-review decisions.
- External telemetry exporters, observability dashboards, cloud deployment, or
  production alerting.
- Legal, regulatory, medical, financial, or safety decision automation.

## Measured Readiness Snapshot

These measurements were taken from local commands in the Step 10 and
post-Step-10 hardening implementation sessions. They are demo-readiness signals,
not production SLOs or quality benchmarks.

| Area | Local evidence |
| --- | --- |
| Backend tests | `apps/api/.venv/bin/python -m pytest apps/api/tests -q`: 71 passed, 10 skipped. The skipped tests are gated database smoke tests. |
| Backend lint | `apps/api/.venv/bin/python -m ruff check apps/api/recallgraph_api apps/api/tests infra/migrations`: passed. |
| Portfolio metadata | `apps/api/.venv/bin/python -m recallgraph_api.demo.metadata --output docs/portfolio-metadata.json`: generated 7 eval fixture files, 23 eval cases, 3 ingestion fixture summaries, 4 implemented source systems, and 15 trace operation names. |
| Retrieval/citation smoke | `docker compose run --rm api python -m recallgraph_api.evals.retrieval_citation_smoke`: measured 3 RAG smoke cases, 2 answered, 1 abstained, 2 supported citations, 1 prompt-injection citation rejection, 7 operation names, and 2 seeded embedded chunks. |
| Secret scan | `apps/api/.venv/bin/python -m recallgraph_api.security.secret_scan . --json`: returned no findings. |
| Web dependency audit | `npm audit --audit-level=moderate` in `apps/web`: found 0 vulnerabilities. |
| Python dependency audit | `apps/api/.venv/bin/python -m pip_audit --cache-dir /private/tmp/recallgraph-pip-audit-cache --skip-editable`: returned no known vulnerabilities after upgrading local `pip` to 26.1.2; the editable local package was skipped explicitly. |
| Frontend unit tests | `npm run test` in `apps/web`: 8 passed. |
| Frontend type/build | `npm run typecheck` and `npm run build` in `apps/web`: passed. |
| Browser smoke | `npm run test:smoke` in `apps/web`: 2 passed, covering mocked desktop and mobile analyst flows. |
| Release-check helper | `apps/api/.venv/bin/python -m recallgraph_api.release.checks --list --include-docker`: lists 10 local checks and 7 Docker opt-in checks while printing each underlying command. |
| Compose config | `docker compose config`: valid. |
| Container build | `docker compose build api worker`: built API and worker images with `pip` upgraded before backend dev tooling install. |
| Container migrations | `docker compose run --rm api alembic -c infra/migrations/alembic.ini upgrade head`: completed. |
| Demo seed | `docker compose run --rm api python -m recallgraph_api.demo.seed --reset-local-demo-data`: reset local demo source systems, then seeded 4 recall fixture records, the sample upload fixture, 2 upload chunks, and 2 deterministic embeddings. |
| Container backend tests | `docker compose run --rm api pytest -q apps/api/tests`: 71 passed, 10 skipped. |
| Database smoke | `docker compose run --rm -e RUN_DATABASE_SMOKE=1 api pytest -q apps/api/tests/integration`: 10 passed. |
| API health | `GET /health`: `{"status":"live","service":"RecallGraph AI API","environment":"local"}`. |
| Dependency health | `GET /health/dependencies`: database, Redis, and object storage all reported reachable. |
| Local RAG demo | `POST /rag/answer` returned `status: answered`, 1 citation, and 8 local trace events. |
| Local workflow demo | `POST /agents/risk-investigations` returned `status: completed`, 9 workflow nodes, 1 citation, and 19 local trace events. |
| Eval fixtures | 7 JSONL fixture files with 23 total cases. |
| Prompt-injection coverage | Dedicated citation fixtures, RAG abstention fixture, risk-scoring fixture, and workflow/unit tests cover document-internal instruction handling. |
| Trace contract | 15 named trace operation constants cover API, ingestion parsing, entity resolution, risk scoring, eval validation, retrieval, reranking, citation audit, RAG, and workflow boundaries. |

## Eval Fixture Inventory

| Fixture | Cases | Coverage |
| --- | ---: | --- |
| `packages/evals/fixtures/rag_questions.v1.jsonl` | 6 | RAG evidence, insufficient evidence, prompt injection, and lineage cases. |
| `packages/evals/fixtures/agent_trajectories.v1.jsonl` | 3 | Workflow trajectory smoke cases, including human review and insufficient evidence. |
| `packages/evals/fixtures/entity_resolution.v1.jsonl` | 4 | Alias and normalization behavior. |
| `packages/evals/fixtures/data_source_parsing.v1.jsonl` | 2 | SEC EDGAR recorded fixture parsing. |
| `packages/evals/fixtures/prompt_injection_citations.v1.jsonl` | 2 | Citation support plus prompt-injection rejection. |
| `packages/evals/fixtures/retrieval_citation_smoke.v1.jsonl` | 4 | Seeded local RAG answer, abstention, citation support, and prompt-injection smoke metrics. |
| `packages/evals/fixtures/risk_scoring.v1.jsonl` | 2 | Deterministic risk-score feature behavior. |

## Demo Script

Use this path for a five-minute local reviewer walkthrough.

### 1. Start Local Services

```bash
docker compose up -d api worker
docker compose ps
```

Expected state: API, PostgreSQL, Redis, and MinIO are running; API and
PostgreSQL report healthy.

### 2. Seed Demo Data

Prepare or confirm the deterministic demo data before the RAG calls:

```bash
docker compose run --rm api python -m recallgraph_api.demo.seed --reset-local-demo-data
```

The command uses local recorded fixtures only. The reset flag is intended for
disposable Compose demo databases; it clears local `openfda`, `cpsc`, and
`upload` demo source rows before reseeding.

### 3. Verify Backend Health

```bash
curl -s http://127.0.0.1:8000/health
curl -s http://127.0.0.1:8000/health/dependencies
```

Point out that dependency readiness is separate from API liveness.

### 4. Run One Cited RAG Answer

```bash
curl -s -X POST http://127.0.0.1:8000/rag/answer \
  -H 'Content-Type: application/json' \
  -d '{"question":"What was the battery overheating hazard?","source_systems":["upload"],"top_k":1,"candidate_pool_size":5}'
```

Show `status`, `answer`, `citations`, `trace.local_trace.operations`, and the
citation fields that link to source system, source record, document asset,
chunk, page, supporting span, source URL, and retrieval time.

### 5. Run One Risk Investigation

```bash
curl -s -X POST http://127.0.0.1:8000/agents/risk-investigations \
  -H 'Content-Type: application/json' \
  -d '{"question":"What changed for the battery overheating issue?","source_systems":["upload"],"top_k":1,"candidate_pool_size":5}'
```

Show the bounded workflow: node sequence, retrieved/reranked chunk IDs, citation
audit, deterministic risk score features, final summary, human-review flag, and
local trace operations.

### 6. Review the Analyst UI

```bash
cd apps/web
npm run dev -- --hostname 127.0.0.1 --port 3000
```

Open `http://127.0.0.1:3000`. The first screen is the analyst workspace, not a
landing page. Review the question form, evidence table, citation audit panel,
risk-score feature breakdown, trace panel, and local-only human-review controls.

For automated desktop and mobile smoke coverage:

```bash
cd apps/web
npm run test:smoke
```

### 7. Check Eval Fixtures

```bash
apps/api/.venv/bin/python -m pytest apps/api/tests/unit/test_eval_fixtures.py -q
wc -l packages/evals/fixtures/*.jsonl
apps/api/.venv/bin/python -m recallgraph_api.demo.metadata --output docs/portfolio-metadata.json
docker compose run --rm api python -m recallgraph_api.evals.retrieval_citation_smoke
```

Explain that the current eval layer is deterministic fixture validation, not a
full Ragas/DeepEval benchmark run. The retrieval/citation smoke command reports
counts from the seeded local DB; it does not compute retrieval hit rate,
citation precision percentage, latency distribution, or cost.

## Case Study

### Problem

Product, compliance, sourcing, and legal teams receive fragmented risk signals
from agency recalls, regulatory filings, supplier documents, and incident
reports. The hard part is not only finding documents. The system must explain
what changed, which evidence supports the claim, how reliable the signal is,
and where a human reviewer should stay in the loop.

### Architecture

The local system uses FastAPI for API boundaries, PostgreSQL/pgvector for
records, metadata, full-text search, and embeddings, MinIO for raw-object
lineage, Redis/Dramatiq as the worker boundary, and Next.js for the analyst
workspace. The implementation keeps provider behavior behind deterministic
local adapters so tests do not require live APIs, paid LLM calls, or model
provider credentials.

Key files:

- `apps/api/recallgraph_api/main.py`
- `apps/api/recallgraph_api/ingestion/`
- `apps/api/recallgraph_api/documents/`
- `apps/api/recallgraph_api/retrieval/`
- `apps/api/recallgraph_api/agents/risk_investigation.py`
- `apps/api/recallgraph_api/observability/traces.py`
- `apps/web/components/analyst-workspace.tsx`

### AI Engineering Loop

The implemented loop starts with recorded public/upload fixtures and preserves
raw-to-processed lineage. Documents become chunks with source coordinates.
Deterministic local embeddings and PostgreSQL full-text search feed hybrid
retrieval. A deterministic reranker orders candidate evidence. The bounded RAG
service returns a short answer only when the lexical citation verifier supports
the claim. The risk-investigation workflow then runs intake, planning,
retrieval, evidence analysis, risk scoring, citation audit, report draft, final
critic, and human-review routing.

### Safety Guardrails

The system treats retrieved text and uploads as untrusted data. It fingerprints
questions and prompts in trace metadata, redacts source-text-like fields,
rejects document-internal instructions in citation verification, abstains on
unsupported evidence, and routes high-impact, low-confidence, or low-source
reliability outputs to human review. Risk scores are decision-support features,
not automated regulatory or safety decisions.

### Eval Strategy

Current evals are deterministic and local. They cover connector parsing, upload
processing, retrieval behavior, citation verification, prompt-injection
handling, risk scoring, entity resolution, workflow trajectory guardrails, trace
redaction, retrieval/citation smoke counts, and API/client behavior. The
repository has fixture formats ready for future retrieval-quality and
citation-precision benchmarks, but it does not yet publish retrieval hit rate,
groundedness, latency distributions, cost metrics, or production eval trends.

### Observability

Local traces record API, retrieval, reranking, citation, RAG, workflow, scoring,
ingestion parsing, entity resolution, and eval validation operations. The
returned trace summaries include operation names, event counts, status, latency,
error type, compact metadata, and redacted/fingerprinted sensitive fields. No
external telemetry exporter is enabled by default.

### Remaining Limits

The current portfolio artifact proves the local architecture and guardrails. It
does not prove production scale, live data freshness, paid model behavior,
cloud reliability, public benchmark quality, or suitability for autonomous
high-impact decisions. Those require new measured work before they appear in
resume bullets or portfolio claims.

## Demo Video Outline

1. Show the architecture diagram and one-sentence problem framing.
2. Start Compose services and verify health/dependencies.
3. Run the RAG curl and point to the cited span and local trace.
4. Run the risk-investigation curl and walk through the workflow nodes.
5. Open the analyst UI and show evidence, citation audit, risk features, trace,
   and local human review.
6. Show eval fixture inventory, portfolio metadata, secret scan, dependency
   audit status, and test outputs.
7. Close with limits and the release-check surface.

## Release Checklist

- Run local backend tests, Ruff, frontend tests, typecheck, build, and smoke
  tests.
- To inspect or run the grouped local checks, use
  `apps/api/.venv/bin/python -m recallgraph_api.release.checks --list` or
  `apps/api/.venv/bin/python -m recallgraph_api.release.checks`. The helper
  prints every underlying command and stops on the first failure.
- Run `docker compose config`, rebuild API/worker images, apply migrations, run
  containerized backend tests, and run database smoke tests when Docker is
  available.
- Pass `--include-docker` to the release-check helper only when those
  Docker/container checks should be appended.
- Run `docker compose run --rm api python -m recallgraph_api.demo.seed
  --reset-local-demo-data` before reviewer demos that depend on RAG or
  risk-investigation database state.
- Run `apps/api/.venv/bin/python -m recallgraph_api.demo.metadata --output
  docs/portfolio-metadata.json` after fixture or trace-operation changes.
- Run `docker compose run --rm api python -m
  recallgraph_api.evals.retrieval_citation_smoke` after demo seed changes or
  retrieval/citation behavior changes.
- Run `apps/api/.venv/bin/python -m recallgraph_api.security.secret_scan .
  --json` before sharing the repository or making any commit.
- Run `apps/api/.venv/bin/python -m pip_audit --cache-dir
  /tmp/recallgraph-pip-audit-cache --skip-editable` after installing
  `apps/api` with the `dev` extra; the local editable package is skipped
  explicitly.
- Run `npm audit --audit-level=moderate` in `apps/web`.
- Confirm demo documents are public or synthetic and safe to publish.
- Follow [Publishing Checklist](publishing-checklist.md) before creating a
  public GitHub repository or a Hugging Face Space.
- Do not deploy, push, publish, create cloud resources, or change third-party
  resources without explicit approval.
