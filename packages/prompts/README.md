# Prompt Registry

Versioned prompt templates and model policies for retrieval, agent nodes, citation judges, and report generation.

Step 8 status:

- `agents/risk_investigation.deterministic.v1.yaml` records the deterministic prompt IDs already referenced by the Step 6 risk-investigation workflow.
- The current prompt entries are metadata scaffolds for local deterministic nodes, not broad LLM generation prompts.
- Provider-backed prompt templates should be added as new versioned files and evaluated before becoming defaults.

Prompt files include owner, version, intended node, input schema, output schema, safety rules, eval dataset, and change log.
