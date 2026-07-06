# Publishing Checklist

## Recommendation

Publish RecallGraph AI on GitHub first.

GitHub is the best primary portfolio surface because the project is a full
monorepo with backend, frontend, Docker Compose, migrations, deterministic
fixtures, tests, release checks, and documentation. That is exactly what a
reviewer needs to inspect.

Hugging Face Spaces is a good optional demo surface later, but it should be a
separate deployment pass. The current demo path uses PostgreSQL/pgvector, Redis,
MinIO, API, worker, and web services through Docker Compose. A Space should be
created only after adding a Space-specific single-container demo or a hosted
dependency plan.

## License

Publish the project under Apache-2.0.

- Keep the top-level `LICENSE` file in the repository.
- Keep `apps/api/pyproject.toml` and `apps/web/package.json` aligned to
  `Apache-2.0`.
- Add a `NOTICE` file only if future third-party code or attribution material
  requires one.
- Do not copy external code, model assets, datasets, or generated artifacts into
  the repository unless their licenses are compatible with Apache-2.0 and their
  attribution requirements are documented.

## Pre-Publish Checks

Run from the repository root:

```bash
apps/api/.venv/bin/python -m recallgraph_api.release.checks --include-docker
apps/api/.venv/bin/python -m recallgraph_api.security.secret_scan . --json
```

Expected release-check summary:

- Backend pytest passes with expected database-smoke skips unless
  `RUN_DATABASE_SMOKE=1` is set inside the Docker path.
- Ruff passes.
- Portfolio metadata regenerates deterministically.
- Secret scan returns `[]`.
- `pip-audit` reports no known vulnerabilities while skipping the local editable
  package.
- `npm audit --audit-level=moderate` reports 0 vulnerabilities.
- Frontend Vitest, typecheck, production build, and Playwright smoke tests pass.
- Docker Compose config, container build, migrations, demo seed,
  retrieval/citation smoke, container backend tests, and database smoke tests
  pass when Docker is available.

## Files That Should Not Be Published

Publish through Git so `.gitignore` excludes local artifacts. Do not manually
drag the full working directory into GitHub or Hugging Face.

Ignored local artifacts include:

- `apps/web/node_modules/`
- `apps/web/.next/`
- `apps/web/test-results/`
- `apps/web/tsconfig.tsbuildinfo`
- `apps/api/.venv/`
- `apps/api/recallgraph_api.egg-info/`
- `__pycache__/`
- `.pytest_cache/`
- `.ruff_cache/`
- local `.env` files
- local runtime data under `data/raw`, `data/processed`, `data/uploads`,
  `data/minio`, `data/postgres`, `data/redis`, and `data/tmp`

## GitHub Setup

Recommended repository settings after push:

- Public repository for portfolio visibility.
- Confirm GitHub detects the repository license as Apache-2.0.
- Enable secret scanning and push protection in GitHub security settings.
- Keep Dependabot enabled through `.github/dependabot.yml`.
- Keep CI enabled through `.github/workflows/ci.yml`.
- Do not add real API keys, provider tokens, populated `.env` files, or private
  customer data.
- Do not claim production readiness, live backfills, cloud deployment, paid
  model behavior, or production decisioning.

Suggested topics:

```text
ai-engineering
rag
fastapi
nextjs
pgvector
llmops
evaluation
portfolio
product-safety
```

## Hugging Face Spaces Path

Use Hugging Face only after choosing a demo shape:

1. **Static portfolio mirror**: link to the GitHub repository and docs; no live
   app runtime.
2. **Single-container demo**: add a Space-specific Dockerfile and README YAML
   with `sdk: docker` and the exposed app port.
3. **Hosted dependency demo**: only if PostgreSQL/pgvector, object storage, and
   Redis are moved to safe hosted services with no secrets committed.

Do not push this monorepo directly as a live Space and expect the Compose demo
to run unchanged. Hugging Face Docker Spaces build one repository image from a
Dockerfile; they do not run the current multi-service Compose stack as-is.

## Final Portfolio Boundary

Safe claims:

- Deterministic local AI risk-intelligence portfolio project.
- Fixture-backed openFDA, CPSC, SEC EDGAR, and upload paths.
- Hybrid retrieval, deterministic reranking, citation objects, and bounded
  cited answers.
- Bounded deterministic risk-investigation workflow with human-review routing.
- Redacted local traces, prompt/model metadata, eval fixtures, secret scan,
  dependency audits, and release-check helper.

Do not claim:

- Live GDELT or NOAA connectors.
- Visual retrieval or table QA.
- Cloud deployment.
- Hosted model-provider calls or paid LLM judge behavior.
- Production legal, medical, financial, regulatory, or safety decisioning.
- Retrieval-quality percentages, latency distributions, cost metrics, or public
  record counts that are not directly measured by the repository.
