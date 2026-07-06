# Next Step Status

The measured post-Step-10 release-preparation pass is complete for the local
portfolio release.

The final release-prep gap was reviewer friction around running the existing
checks. That is now covered by:

```bash
apps/api/.venv/bin/python -m recallgraph_api.release.checks --list
apps/api/.venv/bin/python -m recallgraph_api.release.checks
apps/api/.venv/bin/python -m recallgraph_api.release.checks --include-docker
```

The helper prints each underlying command, stops on the first failure, and keeps
Docker/container checks opt-in through `--include-docker`.

No new implementation prompt is being created from this file. Future work should
start from an explicit scoped request. Planned stretch items such as live
GDELT/NOAA connectors, visual retrieval, table QA, cloud deployment, external
telemetry, hosted model calls, and production decisioning remain outside the
current portfolio release.
