# Observability

OpenTelemetry, Phoenix, LangSmith, logging, and dashboard configuration boundary.

Step 8 status:

- The backend now has a deterministic local trace event contract in
  `apps/api/recallgraph_api/observability/traces.py`.
- FastAPI RAG and risk-investigation routes return local trace summaries in
  response trace metadata.
- Retrieval, hybrid fusion, reranking, citation audit, RAG answer execution,
  workflow execution, and workflow nodes emit compact local spans.
- No external collector, Phoenix project, LangSmith project, or telemetry API
  key is required.
- Trace metadata redacts secret-like fields and full source-text fields before
  events become JSON-serializable payloads.

Future contents:

- Optional OpenTelemetry exporter that maps local operation names to spans.
- Optional Phoenix or LangSmith adapter for local/dev LLM trace inspection.
- Cost, latency, queue, and eval metric dashboards.
- Redaction tests shared by local and exported trace payloads.
