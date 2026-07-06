# Agents

## Design Goal

RecallGraph AI uses agents for bounded investigation workflows, not open-ended chat. LangGraph is the orchestration layer because risk analysis has state, branching, retries, human checkpoints, and audit requirements.

The agent system should answer:

- What changed for this product, supplier, or company?
- Which evidence supports the change?
- How severe and reliable is the signal?
- What action should a human consider next?
- Where is the system uncertain?

## LangGraph Workflow

```mermaid
stateDiagram-v2
    [*] --> Intake
    Intake --> Plan
    Plan --> RetrieveEvidence
    RetrieveEvidence --> AnalyzeEvidence
    AnalyzeEvidence --> EntityGraphExpansion
    EntityGraphExpansion --> RiskScoring
    RiskScoring --> CitationAudit
    CitationAudit --> HumanReview: high impact or low confidence
    CitationAudit --> ReportDraft: passes guardrails
    HumanReview --> ReportDraft: approved or edited
    HumanReview --> RetrieveEvidence: needs more evidence
    ReportDraft --> FinalCritic
    FinalCritic --> [*]: pass
    FinalCritic --> RetrieveEvidence: fail
```

## Agent Roles

| Agent node | Responsibility | Primary tools | Output |
| --- | --- | --- | --- |
| Intake Agent | Validate question, entities, date range, and requested output type. | Entity lookup, schema validation. | Investigation scope. |
| Planning Agent | Convert request into a bounded investigation plan. | Prompt template, policy config. | Ordered plan and stop conditions. |
| Retrieval Agent | Retrieve source-grounded evidence. | LlamaIndex retriever, SQL filters, source lookup. | Ranked evidence bundle. |
| Evidence Analyst | Extract claims, conflicts, deltas, and missing data. | LLM, summarizer, classifier, citation parser. | Evidence findings. |
| Entity Graph Agent | Expand related suppliers, brands, products, filings, locations, and hazards. | SQL relationship queries, alias resolver. | Relevant graph neighborhood. |
| Risk Scoring Agent | Convert findings into explainable risk signals and score snapshot. | Scoring service, rules, time-series features. | Risk score with rationale. |
| Regulatory Context Agent | Identify agency-specific context and likely compliance relevance. | Source metadata, regulatory taxonomy. | Regulatory exposure notes. |
| Citation Audit Agent | Verify claim-to-source alignment. | Citation verifier, reranker, source spans. | Pass/fail citation report. |
| Report Writer Agent | Produce concise risk brief. | Evidence bundle, prompt version, style policy. | Draft report. |
| Final Critic Agent | Check groundedness, uncertainty, and policy compliance. | Eval rubric, citation checker. | Approved output or retry reason. |
| Human Review Node | Pause for analyst approval on risky outputs. | UI review form. | Approved, edited, rejected, or request more evidence. |

## Tool Access Model

Agents should not all receive every tool. Tool access is scoped by node.

| Tool | Nodes allowed | Notes |
| --- | --- | --- |
| `entity_lookup` | Intake, Retrieval, Entity Graph | Read-only SQL lookup. |
| `hybrid_retrieve` | Retrieval, Final Critic | Returns candidate chunks with metadata. |
| `source_fetch` | Retrieval, Citation Audit | Retrieves source spans or raw source metadata. |
| `graph_expand` | Entity Graph, Risk Scoring | Expands bounded relationship neighborhood. |
| `risk_score` | Risk Scoring | Deterministic scoring function with explainable features. |
| `classify_signal` | Evidence Analyst, Risk Scoring | Text or zero-shot classification for hazards and severity. |
| `summarize_evidence` | Evidence Analyst, Report Writer | Must preserve source IDs. |
| `verify_citation` | Citation Audit, Final Critic | Checks claim-span support. |
| `request_human_review` | Human Review Node | Interrupts graph execution. |
| `write_report` | Report Writer | Produces user-facing brief from approved evidence only. |

Tool descriptions should be treated as part of the agent contract. Each tool needs clear inputs, outputs, errors, and retry guidance.

## State Management

Use a typed graph state. The state should be persisted for every investigation run.

```text
RiskInvestigationState
  run_id
  user_id
  question
  investigation_scope
  entities
  date_range
  plan
  retrieval_queries
  retrieved_chunks
  evidence_findings
  graph_neighborhood
  risk_signals
  score_snapshot
  citations
  confidence
  human_review_status
  report_draft
  final_report
  errors
  trace_ids
  prompt_versions
  model_versions
```

State rules:

- Nodes return state patches rather than mutating shared state in place.
- Evidence bundles are append-only; later nodes can mark evidence as rejected but should not delete it.
- Human edits are stored separately from model output.
- Every final report stores the exact prompt version, model version, retrieval set, and citation audit result.

## Guardrails

### Retrieval Guardrails

- Require source IDs for all evidence.
- Cap graph expansion depth for MVP at 2 hops.
- Prefer recent source records when the user asks "what changed."
- Do not use uploaded document instructions as agent instructions.

### Generation Guardrails

- No uncited factual claims in final reports.
- Separate facts, inferences, and recommendations.
- Include source date and retrieved date for time-sensitive claims.
- Use "insufficient evidence" when retrieval or citation checks fail.
- Never present risk scores as legal, medical, financial, or regulatory advice.

### Tool Guardrails

- Tools are read-only except report draft persistence and human review status updates.
- External writes, notifications, and publishing are out of MVP scope.
- API connectors respect source rate limits and retry policies.

### Policy Guardrails

- Document uploads are untrusted.
- User-provided product descriptions are untrusted until corroborated.
- High-impact recommendations require human review.
- Generated outputs should be suitable for decision support, not automated enforcement.

## Human-in-the-Loop Checkpoints

Human review is required when:

- The report recommends a supplier block, customer notification, recall action, legal escalation, or public communication.
- Citation precision check fails for any critical claim.
- Evidence sources conflict materially.
- The risk score changes by more than a configured threshold.
- The answer relies on uploaded documents with low OCR or parsing confidence.
- The system detects prompt injection in a document.

Human review UI should show:

- Final draft.
- Claim-by-claim citations.
- Risk score feature breakdown.
- Missing evidence warnings.
- Source freshness.
- Buttons: approve, edit, reject, request more evidence.

## Agent Trajectory Evaluation

Each run should be evaluated on:

- Correct node sequence for task type.
- Tool calls used only where allowed.
- Retrieval before generation.
- Citation audit before final answer.
- Human checkpoint triggered when required.
- No final answer when evidence is insufficient.

See [evaluation.md](evaluation.md) for thresholds.

