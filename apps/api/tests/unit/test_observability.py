import json
from uuid import uuid4

import pytest

from recallgraph_api.llmops.model_registry import ModelCapability, list_model_registry
from recallgraph_api.observability.traces import LocalTraceCollector


def test_local_trace_events_are_json_serializable_and_redact_sensitive_payloads() -> None:
    collector = LocalTraceCollector(trace_id="trace-test", run_id="run-test")
    chunk_id = uuid4()

    with collector.capture_span(
        "rag.answer",
        metadata={
            "api_key": "sk-test-secret",
            "source_text": "Full retrieved evidence text must never enter local traces.",
            "query_hash": "abc123",
            "chunk_ids": [chunk_id],
        },
    ) as span:
        span.set_metadata(
            authorization="Bearer hidden",
            supporting_span="Full retrieved evidence text must never enter local traces.",
        )

    summary = collector.as_summary()
    payload = json.dumps(summary)
    event = summary["events"][0]

    assert summary["trace_id"] == "trace-test"
    assert summary["run_id"] == "run-test"
    assert summary["event_count"] == 1
    assert summary["operations"] == ["rag.answer"]
    assert event["span_id"] == "span-0001"
    assert event["run_id"] == "run-test"
    assert event["operation_name"] == "rag.answer"
    assert event["status"] == "ok"
    assert event["latency_ms"] >= 0
    assert event["metadata"]["api_key"] == "[redacted]"
    assert event["metadata"]["authorization"] == "[redacted]"
    assert event["metadata"]["source_text"] == "[redacted]"
    assert event["metadata"]["supporting_span"] == "[redacted]"
    assert str(chunk_id) in payload
    assert "sk-test-secret" not in payload
    assert "Full retrieved evidence text" not in payload


def test_local_trace_events_capture_error_type() -> None:
    collector = LocalTraceCollector(trace_id="trace-error")

    with pytest.raises(ValueError, match="boom"):
        with collector.capture_span("retrieval.search"):
            raise ValueError("boom")

    event = collector.as_summary()["events"][0]

    assert event["operation_name"] == "retrieval.search"
    assert event["status"] == "error"
    assert event["error_type"] == "ValueError"
    assert event["latency_ms"] >= 0


def test_model_registry_lists_deterministic_local_boundaries() -> None:
    entries = list_model_registry()
    by_id = {entry.model_id: entry for entry in entries}

    assert by_id["deterministic-local-hash-embedding"].capability == ModelCapability.EMBEDDING
    assert by_id["deterministic-local-reranker"].capability == ModelCapability.RERANKING
    assert (
        by_id["deterministic-lexical-citation-verifier"].capability
        == ModelCapability.CITATION_VERIFIER
    )
    assert by_id["deterministic-risk-quality-scorer"].capability == ModelCapability.RISK_SCORING
    assert all(entry.local_only for entry in entries)
    assert all(entry.provider == "local" for entry in entries)
