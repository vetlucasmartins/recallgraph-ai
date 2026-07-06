# Ingestion Service

Public-source connector and scheduling boundary.

Step 2 status: the first connector foundation is implemented inside the backend package at `apps/api/recallgraph_api/ingestion`.

Implemented:

- Connector contract with fetch windows, pagination cursor, rate policy, raw payload metadata, idempotency key, and normalized recall records.
- openFDA device enforcement parser using recorded fixtures.
- CPSC recall parser using recorded fixtures.
- Idempotent persistence into `source_record`, `company`, `product`, and `recall_event`.

Still pending:

- Live public API client execution.
- Scheduled ingestion jobs.
- Bulk backfill and progress tracking.
