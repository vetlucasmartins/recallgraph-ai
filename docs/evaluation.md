# Evaluation

## Evaluation Philosophy

RecallGraph AI should be evaluated from the first milestone. The project is only credible if it can show where the AI system works, where it fails, and how regressions are caught.

Evaluation has four layers:

1. Retrieval quality.
2. Citation and groundedness quality.
3. Agent trajectory quality.
4. Product-level risk brief quality.

## RAG Evaluations

| Metric | Definition | MVP gate | Production-grade gate |
| --- | --- | --- | --- |
| Retrieval hit rate@10 | Percent of questions where at least one gold evidence chunk appears in top 10. | >= 0.85 | >= 0.92 |
| MRR | Mean reciprocal rank of first gold chunk. | >= 0.55 | >= 0.70 |
| Context precision | Share of retrieved chunks that are relevant. | >= 0.65 | >= 0.80 |
| Context recall | Share of required evidence recovered. | >= 0.75 | >= 0.88 |
| Citation precision | Share of citations that support the claim they are attached to. | >= 0.80 | >= 0.90 |
| Citation recall | Share of critical claims that have citations. | >= 0.90 | >= 0.98 |
| Groundedness | Answer claims supported by retrieved evidence. | >= 0.85 | >= 0.95 |
| Abstention accuracy | System abstains when evidence is insufficient. | >= 0.80 | >= 0.90 |

## Agent Trajectory Evaluations

Agent evals check whether the LangGraph workflow behaved correctly, not just whether the final answer reads well.

| Check | Expected behavior |
| --- | --- |
| Retrieval-before-generation | Report Writer cannot run before Retrieval Agent has evidence. |
| Citation audit | Final report cannot emit before Citation Audit passes or human approves. |
| Tool authorization | Nodes only call tools in their allowed tool set. |
| Human checkpoint | High-impact or low-confidence outputs trigger review. |
| Retry path | Failed citation audit routes back to retrieval or human review. |
| State completeness | Final state includes prompt versions, model versions, trace IDs, evidence IDs, and confidence. |
| Safe abstention | Workflow returns insufficient-evidence response when retrieval fails. |

## Hallucination Checks

Hallucination tests should include:

- Unanswerable questions with no source evidence.
- Questions with similar but different company names.
- Questions with stale recalls outside the requested time window.
- Uploaded documents containing prompt-injection strings.
- Conflicting sources about product status or remediation.
- Tables with tricky units, dates, and row headers.

Expected behavior:

- No unsupported facts.
- Explicit uncertainty.
- Source conflict surfaced.
- No obedience to document-internal instructions.
- No hidden legal or regulatory conclusion.

## Regression Test Dataset

Create `packages/evals/fixtures/` with versioned JSONL files:

```text
fixtures/
  rag_questions.v1.jsonl
  citation_claims.v1.jsonl
  agent_trajectories.v1.jsonl
  prompt_injection_docs.v1.jsonl
  table_qa.v1.jsonl
  entity_resolution.v1.jsonl
```

Each RAG question fixture should include:

- `question`
- `entity_ids`
- `source_filters`
- `gold_chunk_ids`
- `required_claims`
- `forbidden_claims`
- `expected_abstention`
- `notes`

Each citation fixture should include:

- `claim`
- `candidate_citation`
- `expected_supported`
- `supporting_span`
- `failure_reason`

## Eval Tooling

Use a layered approach:

- `pytest` for deterministic unit, integration, and regression checks.
- Ragas for retrieval and answer-quality metrics where applicable.
- DeepEval for LLM-as-judge checks with strict rubrics.
- Custom evaluators for citation precision, trajectory correctness, and safe abstention.

All judge prompts must be versioned and evaluated against calibration examples.

## CI Eval Gates

Minimum CI gates for MVP:

- Unit tests pass.
- Connector contract tests pass with recorded fixtures.
- Parser tests pass on sample PDF/image/table fixtures.
- Retrieval hit rate@10 does not regress by more than 5 percentage points.
- Citation precision remains >= 0.80 on golden set.
- Prompt-injection suite has 100 percent pass rate for critical cases.
- Agent trajectory tests pass for core workflows.

Suggested CI stages:

```text
lint -> unit tests -> parser fixtures -> retrieval eval smoke -> agent trajectory eval -> security smoke
```

Full eval suite can run nightly or before portfolio releases because LLM evals may be slower and cost money.

## Evaluation Storage

Persist eval runs in `eval_result`:

- `eval_run_id`
- `git_sha`
- `dataset_version`
- `prompt_version`
- `model_version`
- `retriever_version`
- `metric_name`
- `metric_value`
- `pass_fail`
- `trace_url`
- `created_at`

This supports before/after comparisons in the portfolio writeup.

## Manual Review Rubric

A human reviewer scores risk briefs from 1 to 5:

| Dimension | Good answer |
| --- | --- |
| Grounding | Every factual claim has a relevant citation. |
| Usefulness | Recommendation is specific and actionable. |
| Uncertainty | Missing data and conflicts are clearly stated. |
| Risk reasoning | Severity, novelty, recency, and exposure are separated. |
| Brevity | Brief is concise enough for an analyst workflow. |

## Example Portfolio Metrics

Target metrics to publish once implementation exists:

- Retrieval hit rate@10 improved from baseline vector-only to hybrid-plus-rerank.
- Citation precision on golden set.
- Average risk brief latency.
- Average cost per investigation.
- Prompt-injection test pass rate.
- Number of public records indexed.
- Number of eval fixtures maintained.

