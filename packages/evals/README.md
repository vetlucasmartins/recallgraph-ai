# Evaluation Package

Evaluation fixtures, judge prompts, regression tests, and metric configuration for RecallGraph AI.

Step 9 status: deterministic RAG, trajectory, entity-resolution, data-source,
risk-scoring, and prompt-injection/citation fixtures exist under
`fixtures/`.

Current contents:

- `fixtures/rag_questions.v1.jsonl`: small bounded-question set with gold chunk IDs,
  required/forbidden claims, insufficient-evidence cases, and prompt-injection coverage.
- `fixtures/agent_trajectories.v1.jsonl`: deterministic workflow trajectory smoke cases.
- `fixtures/entity_resolution.v1.jsonl`: alias, punctuation, casing, and similar-but-distinct entity cases.
- `fixtures/data_source_parsing.v1.jsonl`: SEC EDGAR fixture parsing expectations.
- `fixtures/risk_scoring.v1.jsonl`: deterministic risk feature and score expectations.
- `fixtures/prompt_injection_citations.v1.jsonl`: citation safety cases for prompt-injection-tainted spans.

Expected future contents:

- Larger golden RAG question fixtures.
- Full citation support fixture runner.
- Table-QA fixtures once table extraction exists.
- Nightly eval runner and persisted eval-history comparison.
