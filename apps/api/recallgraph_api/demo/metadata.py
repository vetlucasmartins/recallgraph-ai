from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from recallgraph_api.ingestion.cpsc import CPSCRecallConnector
from recallgraph_api.ingestion.openfda import OpenFDADeviceEnforcementConnector
from recallgraph_api.ingestion.sec_edgar import SecCompanySubmissionsConnector
from recallgraph_api.observability.traces import TraceOperation

DEMO_RETRIEVED_AT = datetime(2026, 7, 2, 12, 0, tzinfo=UTC)
IMPLEMENTED_SOURCE_SYSTEMS = ("cpsc", "openfda", "sec_edgar", "upload")
DEMO_SEEDED_SOURCE_SYSTEMS = ("cpsc", "openfda", "upload")


def build_portfolio_metadata(project_root: Path | None = None) -> dict[str, Any]:
    root = project_root or find_project_root()
    eval_fixture_dir = root / "packages" / "evals" / "fixtures"
    ingestion_fixture_dir = root / "apps" / "api" / "tests" / "fixtures" / "ingestion"

    return {
        "schema_version": "portfolio-metadata.v1",
        "scope": "deterministic local portfolio facts only",
        "implemented_source_systems": list(IMPLEMENTED_SOURCE_SYSTEMS),
        "demo_seed": {
            "command": (
                "docker compose run --rm api "
                "python -m recallgraph_api.demo.seed --reset-local-demo-data"
            ),
            "seeded_source_systems": list(DEMO_SEEDED_SOURCE_SYSTEMS),
            "demo_document": "apps/api/tests/fixtures/documents/sample_recall_notice.pdf",
            "demo_questions": [
                "What was the battery overheating hazard?",
                "What changed for the battery overheating issue?",
            ],
        },
        "eval_fixtures": summarize_eval_fixtures(eval_fixture_dir),
        "ingestion_fixtures": summarize_ingestion_fixtures(ingestion_fixture_dir),
        "trace_operations": {
            "count": len(TraceOperation),
            "names": [operation.value for operation in TraceOperation],
        },
    }


def summarize_eval_fixtures(fixture_dir: Path) -> dict[str, Any]:
    files = {}
    for path in sorted(fixture_dir.glob("*.jsonl")):
        files[path.name] = {"case_count": count_jsonl_rows(path)}

    return {
        "file_count": len(files),
        "case_count": sum(int(summary["case_count"]) for summary in files.values()),
        "files": files,
    }


def summarize_ingestion_fixtures(fixture_dir: Path) -> dict[str, dict[str, Any]]:
    openfda_records = OpenFDADeviceEnforcementConnector().parse_records(
        load_json(fixture_dir / "openfda_device_enforcement.json"),
        DEMO_RETRIEVED_AT,
    )
    cpsc_records = CPSCRecallConnector().parse_records(
        load_json(fixture_dir / "cpsc_recalls.json"),
        DEMO_RETRIEVED_AT,
    )
    sec_records = SecCompanySubmissionsConnector(cik="0000320193").parse_records(
        load_json(fixture_dir / "sec_company_submissions.json"),
        DEMO_RETRIEVED_AT,
    )

    return {
        "openfda_device_enforcement.json": {
            "source_system": "openfda",
            "record_count": len(openfda_records),
        },
        "cpsc_recalls.json": {
            "source_system": "cpsc",
            "record_count": len(cpsc_records),
        },
        "sec_company_submissions.json": {
            "source_system": "sec_edgar",
            "record_count": len(sec_records),
        },
    }


def count_jsonl_rows(path: Path) -> int:
    return sum(1 for line in path.read_text(encoding="utf-8").splitlines() if line.strip())


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def find_project_root(start: Path | None = None) -> Path:
    current = (start or Path.cwd()).resolve()
    for candidate in (current, *current.parents):
        if is_project_root(candidate):
            return candidate
    for candidate in Path(__file__).resolve().parents:
        if is_project_root(candidate):
            return candidate
    raise FileNotFoundError("could not find RecallGraph AI project root")


def is_project_root(path: Path) -> bool:
    return (
        path / "apps" / "api" / "pyproject.toml"
    ).exists() and (
        path / "apps" / "api" / "tests" / "fixtures"
    ).exists()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate deterministic portfolio metadata.")
    parser.add_argument(
        "--output",
        type=Path,
        help="Optional output JSON path. Defaults to stdout.",
    )
    args = parser.parse_args(argv)

    metadata = build_portfolio_metadata()
    payload = json.dumps(metadata, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
