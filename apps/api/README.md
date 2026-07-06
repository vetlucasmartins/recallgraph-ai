# API App

FastAPI service boundary for RecallGraph AI.

Step 1 status: local backend foundation implemented.

Implemented:

- FastAPI app factory and health endpoints.
- Environment-driven settings.
- Database, Redis, and object-storage dependency checks.
- Test harness for unit and integration tests.
- Dramatiq worker skeleton that can start without processing public data.

Verified local commands:

```bash
cd apps/api
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/python -m pytest -q
.venv/bin/python -m ruff check .
```

Verified container commands from the repository root:

```bash
docker compose up --build -d
docker compose run --rm api pytest -q apps/api/tests
docker compose run --rm -e RUN_DATABASE_SMOKE=1 api pytest -q apps/api/tests/integration
```

Endpoints:

- `GET /health`: API liveness.
- `GET /health/dependencies`: readiness for PostgreSQL, Redis, and S3-compatible object storage.
