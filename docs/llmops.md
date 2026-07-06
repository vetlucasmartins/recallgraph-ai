# LLMOps

## Goals

The LLMOps layer makes model behavior observable, testable, and replaceable. RecallGraph AI should avoid hidden prompts and hardcoded provider assumptions.

## Prompt Versioning

Prompts live under `packages/prompts/` and are versioned like code.

Recommended structure:

```text
packages/prompts/
  retrieval/
    query_rewrite.v1.yaml
  agents/
    planning_agent.v1.yaml
    evidence_analyst.v1.yaml
    report_writer.v1.yaml
    final_critic.v1.yaml
  judges/
    citation_support_judge.v1.yaml
    groundedness_judge.v1.yaml
```

Each prompt file should include:

- `id`
- `version`
- `owner`
- `intended_node`
- `model_family`
- `input_schema`
- `output_schema`
- `safety_rules`
- `eval_dataset`
- `change_log`

Prompt changes require eval runs before merge.

## Model Registry and Fallback

Create a model registry instead of scattering model names through the codebase.

```text
model_registry:
  text_embedding:
    primary: hf_sentence_embedding_local
    fallback: hosted_embedding_provider
  reranker:
    primary: hf_cross_encoder
    fallback: llm_reranker
  document_qa:
    primary: hf_document_qa
    fallback: commercial_multimodal_llm
  report_generation:
    primary: commercial_llm_small
    fallback: commercial_llm_large
```

Fallback rules:

- Fallback only on explicit failure classes: timeout, rate limit, unsupported modality, or low confidence.
- Persist primary and fallback model IDs in trace metadata.
- Track fallback rate as a quality and reliability metric.
- Do not silently change model behavior without recording model version.

## Cost Tracking

Track cost at three levels:

- Per model call.
- Per agent run.
- Per user-facing investigation.

Fields:

- `provider`
- `model`
- `prompt_version`
- `input_tokens`
- `output_tokens`
- `cached_tokens`
- `latency_ms`
- `estimated_cost_usd`
- `run_id`
- `node_name`

MVP budget targets:

- Typical entity profile load: under $0.02.
- Typical risk investigation: under $0.25.
- Full eval smoke run: under $2.00.

## Latency Budgets

| Operation | MVP p95 target | Notes |
| --- | --- | --- |
| Entity search | < 500 ms | SQL and full-text only. |
| Evidence retrieval | < 3 seconds | Hybrid retrieval plus rerank. |
| Uploaded document parse | Async, status within 1 second | Parsing can take minutes. |
| Risk investigation | < 30 seconds | Use async status for longer runs. |
| Report generation | < 15 seconds | After retrieval and scoring complete. |
| Eval smoke run | < 5 minutes | Small fixture subset in CI. |

## Observability

Trace every user-facing investigation across:

- API request.
- LangGraph node execution.
- Tool calls.
- Retrieval queries.
- Reranking.
- Model calls.
- Citation audit.
- Human review.
- Final report generation.

Recommended stack:

- OpenTelemetry for general traces and metrics.
- Phoenix or LangSmith for LLM trace inspection.
- Structured JSON logs for worker jobs.
- PostgreSQL eval tables for durable metric history.

Trace attributes:

- `run_id`
- `user_id` or demo user ID
- `workflow_name`
- `node_name`
- `prompt_version`
- `model`
- `retriever_version`
- `dataset_version`
- `source_systems`
- `latency_ms`
- `cost_usd`
- `success`
- `error_type`

## Step 8 Local Trace Foundation

Step 8 implements a deterministic local trace boundary before adding external
telemetry exporters.

Implemented boundaries:

- `apps/api/recallgraph_api/observability/traces.py` defines JSON-serializable
  trace events with `trace_id`, `span_id`, optional parent span, run ID,
  operation name, latency, status, error type, and compact metadata.
- Local traces are emitted for API RAG answers, API risk investigations,
  hybrid retrieval, vector search, lexical search, hybrid fusion, reranking,
  citation audit, RAG answer execution, the risk-investigation workflow, and
  each workflow node.
- Trace metadata redacts secret-like keys and source-text-like keys such as
  `source_text`, `text_content`, `supporting_span`, `quoted_span`, API keys,
  authorization headers, tokens, passwords, and database URLs.
- User questions, prompts, claims, and query text are represented by hashes and
  character counts when they appear in trace metadata.
- The analyst UI renders the returned trace ID, operation count, operation
  names, and trace errors without adding backend write actions.

This is intentionally not a Phoenix, LangSmith, or OpenTelemetry deployment
yet. External exporters should be optional adapters over the local event
contract, with tests proving that exporter payloads preserve the same redaction
rules.

## Step 8 Model and Prompt Registry

Implemented scaffolding:

- `apps/api/recallgraph_api/llmops/model_registry.py` centralizes deterministic
  local model boundaries for embeddings, reranking, citation verification, risk
  scoring, and a future provider-adapter placeholder.
- `packages/prompts/agents/risk_investigation.deterministic.v1.yaml` records
  prompt IDs and versions already referenced by the deterministic workflow
  nodes.
- The existing `agent_run` persistence path continues to store prompt, model,
  tool, output, and trace metadata for risk investigations.

Provider-backed prompts and hosted model adapters should be added as new
versioned entries after eval fixtures exist for the new behavior.

## Monitoring

MVP dashboards:

- Ingestion success/failure by source.
- Queue depth and worker failures.
- Parse failures by file type.
- Retrieval latency and hit rate on eval runs.
- LLM cost by workflow.
- Citation audit pass/fail rate.
- Human review trigger rate.
- Prompt-injection detection count.

Alert candidates:

- Public connector failure for more than 24 hours.
- Eval gate failure on main branch.
- Cost per investigation exceeds threshold.
- Citation precision drops below threshold.
- Prompt-injection critical test failure.

## Deployment Lifecycle

### Local Development

- Docker Compose for database, Redis, MinIO, API, workers, and web app.
- Local model stubs or small models for smoke tests.
- Recorded API fixtures for connector tests.

### Preview

- Seeded public sample dataset.
- Eval smoke suite runs before preview deployment.
- Trace backend enabled.

### Portfolio Release

- Full eval suite run.
- Demo script tested.
- Public API quotas checked.
- Uploaded demo docs scanned and verified non-sensitive.
- README metrics updated from actual eval results.

## Rollback

Rollback triggers:

- Eval gates fail.
- Citation precision falls below threshold.
- Cost doubles without expected quality improvement.
- Latency p95 exceeds budget.
- Model provider outage affects core demo path.

Rollback strategy:

- Prompts are versioned and can revert independently.
- Model registry can pin previous provider/model versions.
- Index versions are stored and can be rebuilt.
- Raw data remains immutable for reprocessing.

## LLMOps Anti-Patterns to Avoid

- Hidden prompts inside service functions.
- One giant prompt for every agent role.
- Model names hardcoded in business logic.
- RAG answers without citation-level evals.
- LLM judges without calibration examples.
- Cost tracking only through provider dashboards.
- No distinction between facts, inferences, and recommendations.
