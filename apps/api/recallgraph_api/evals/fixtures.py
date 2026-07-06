from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from recallgraph_api.observability.traces import (
    LocalTraceCollector,
    TraceOperation,
    capture_optional_span,
)

REQUIRED_FIELDS = {
    "entity_resolution": frozenset(
        {"case_id", "raw_name", "expected_entity_id", "expected_match", "min_score"}
    ),
    "data_source_parsing": frozenset(
        {
            "case_id",
            "source_system",
            "fixture",
            "expected_records",
            "expected_source_record_id",
            "live_network_required",
        }
    ),
    "risk_scoring": frozenset({"case_id", "input", "expected"}),
    "prompt_injection_citations": frozenset(
        {
            "case_id",
            "claim",
            "candidate_citation",
            "expected_supported",
            "expected_prompt_injection_detected",
        }
    ),
}


@dataclass(frozen=True, slots=True)
class FixtureValidationResult:
    path: str
    dataset_kind: str
    row_count: int
    valid: bool
    errors: tuple[str, ...] = ()


def validate_fixture_dataset(
    path: Path,
    *,
    dataset_kind: str,
    trace_collector: LocalTraceCollector | None = None,
) -> FixtureValidationResult:
    with capture_optional_span(
        trace_collector,
        TraceOperation.EVAL_FIXTURE_VALIDATE,
        metadata={"dataset_kind": dataset_kind, "fixture_name": path.name},
    ) as span:
        result = _validate_fixture_dataset(path, dataset_kind=dataset_kind)
        if span is not None:
            span.set_metadata(
                row_count=result.row_count,
                valid=result.valid,
                error_count=len(result.errors),
            )
        return result


def _validate_fixture_dataset(path: Path, *, dataset_kind: str) -> FixtureValidationResult:
    required = REQUIRED_FIELDS.get(dataset_kind)
    if required is None:
        raise ValueError(f"unknown fixture dataset kind: {dataset_kind}")

    errors: list[str] = []
    rows = load_jsonl_fixture(path)
    for index, row in enumerate(rows, start=1):
        missing = sorted(required - set(row))
        if missing:
            errors.append(f"row {index} missing fields: {', '.join(missing)}")
    return FixtureValidationResult(
        path=str(path),
        dataset_kind=dataset_kind,
        row_count=len(rows),
        valid=not errors and bool(rows),
        errors=tuple(errors),
    )


def load_jsonl_fixture(path: Path) -> list[dict[str, Any]]:
    rows = []
    for index, line in enumerate(path.read_text().splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path} row {index} is not valid JSON") from exc
        if not isinstance(row, dict):
            raise ValueError(f"{path} row {index} must be a JSON object")
        rows.append(row)
    return rows
