# Migrations

Database migration boundary for PostgreSQL and pgvector.

Step 1 status: Alembic migration tooling and the initial platform schema are implemented.

Implemented:

- Migration tooling configuration.
- Initial tables for source records, documents, chunks, entities, risk signals, agent runs, and eval results.
- Offline SQL generation verification.

Verified local command from the repository root:

```bash
apps/api/.venv/bin/python -m alembic -c infra/migrations/alembic.ini upgrade head --sql
```

Verified Docker migration command from the repository root:

```bash
docker compose run --rm api alembic -c infra/migrations/alembic.ini upgrade head
```
