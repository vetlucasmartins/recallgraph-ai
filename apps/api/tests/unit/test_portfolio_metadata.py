from pathlib import Path

from recallgraph_api.demo.metadata import build_portfolio_metadata
from recallgraph_api.observability.traces import TraceOperation

PROJECT_ROOT = Path(__file__).resolve().parents[4]


def test_portfolio_metadata_uses_only_deterministic_local_counts() -> None:
    metadata = build_portfolio_metadata(PROJECT_ROOT)

    assert metadata["schema_version"] == "portfolio-metadata.v1"
    assert metadata["implemented_source_systems"] == [
        "cpsc",
        "openfda",
        "sec_edgar",
        "upload",
    ]
    assert metadata["eval_fixtures"]["file_count"] == 7
    assert metadata["eval_fixtures"]["case_count"] == 23
    assert (
        metadata["eval_fixtures"]["files"]["retrieval_citation_smoke.v1.jsonl"][
            "case_count"
        ]
        == 4
    )
    assert metadata["ingestion_fixtures"]["openfda_device_enforcement.json"]["record_count"] == 2
    assert metadata["ingestion_fixtures"]["cpsc_recalls.json"]["record_count"] == 2
    assert metadata["ingestion_fixtures"]["sec_company_submissions.json"]["record_count"] == 2
    assert metadata["trace_operations"]["count"] == len(TraceOperation)
    assert "retrieval_hit_rate" not in metadata
    assert "citation_precision" not in metadata
    assert "latency_distribution" not in metadata
    assert "cost" not in metadata
