from pathlib import Path

from recallgraph_api.evals.fixtures import validate_fixture_dataset
from recallgraph_api.observability.traces import LocalTraceCollector

FIXTURE_DIR = Path(__file__).resolve().parents[4] / "packages" / "evals" / "fixtures"


def test_step9_eval_fixtures_have_required_fields_and_trace_metadata() -> None:
    collector = LocalTraceCollector(trace_id="trace-evals")

    results = [
        validate_fixture_dataset(
            FIXTURE_DIR / "entity_resolution.v1.jsonl",
            dataset_kind="entity_resolution",
            trace_collector=collector,
        ),
        validate_fixture_dataset(
            FIXTURE_DIR / "data_source_parsing.v1.jsonl",
            dataset_kind="data_source_parsing",
            trace_collector=collector,
        ),
        validate_fixture_dataset(
            FIXTURE_DIR / "risk_scoring.v1.jsonl",
            dataset_kind="risk_scoring",
            trace_collector=collector,
        ),
        validate_fixture_dataset(
            FIXTURE_DIR / "prompt_injection_citations.v1.jsonl",
            dataset_kind="prompt_injection_citations",
            trace_collector=collector,
        ),
    ]

    assert all(result.valid for result in results)
    assert [result.row_count for result in results] == [4, 2, 2, 2]
    assert collector.as_summary()["operations"] == [
        "eval.fixture.validate",
        "eval.fixture.validate",
        "eval.fixture.validate",
        "eval.fixture.validate",
    ]
