from __future__ import annotations

import hashlib
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from enum import StrEnum
from time import perf_counter
from typing import Any
from uuid import UUID, uuid4

REDACTED = "[redacted]"
MAX_INLINE_STRING_LENGTH = 160
SENSITIVE_KEY_PARTS = (
    "api_key",
    "authorization",
    "database_url",
    "document_text",
    "full_text",
    "input_text",
    "normalized_input",
    "password",
    "quoted_span",
    "raw_text",
    "redis_url",
    "retrieved_text",
    "s3_secret",
    "secret",
    "source_text",
    "supporting_span",
    "text_content",
    "token",
)
FINGERPRINT_KEYS = {
    "answer",
    "claim",
    "lexical_query",
    "original_query",
    "prompt",
    "query",
    "question",
    "retrieval_query",
}


class TraceStatus(StrEnum):
    OK = "ok"
    ERROR = "error"


class TraceOperation(StrEnum):
    API_RAG_ANSWER = "api.rag.answer"
    API_RISK_INVESTIGATION = "api.risk_investigation"
    INGESTION_PARSE = "ingestion.parse"
    ENTITY_RESOLUTION = "entity_resolution.resolve"
    RISK_SCORING = "risk.scoring"
    EVAL_FIXTURE_VALIDATE = "eval.fixture.validate"
    RETRIEVAL_SEARCH = "retrieval.search"
    RETRIEVAL_HYBRID = "retrieval.hybrid"
    RETRIEVAL_VECTOR_SEARCH = "retrieval.vector_search"
    RETRIEVAL_LEXICAL_SEARCH = "retrieval.lexical_search"
    RETRIEVAL_HYBRID_FUSION = "retrieval.hybrid_fusion"
    RETRIEVAL_RERANK = "retrieval.rerank"
    CITATION_AUDIT = "citation.audit"
    RAG_ANSWER = "rag.answer"
    RISK_INVESTIGATION_WORKFLOW = "risk_investigation.workflow"


TraceMetadataValue = str | int | float | bool | None | dict[str, Any] | list[Any]


@dataclass(frozen=True, slots=True)
class TraceEvent:
    trace_id: str
    span_id: str
    parent_span_id: str | None
    run_id: str | None
    operation_name: str
    status: TraceStatus
    latency_ms: float
    error_type: str | None
    metadata: dict[str, TraceMetadataValue] = field(default_factory=dict)

    def as_dict(self) -> dict[str, object]:
        return {
            "trace_id": self.trace_id,
            "span_id": self.span_id,
            "parent_span_id": self.parent_span_id,
            "run_id": self.run_id,
            "operation_name": self.operation_name,
            "status": self.status.value,
            "latency_ms": self.latency_ms,
            "error_type": self.error_type,
            "metadata": self.metadata,
        }


class LocalTraceSpan:
    def __init__(
        self,
        *,
        collector: LocalTraceCollector,
        event_index: int,
        span_id: str,
        metadata: Mapping[str, Any] | None,
    ) -> None:
        self._collector = collector
        self._event_index = event_index
        self._metadata = dict(metadata or {})
        self._span_id = span_id
        self._status = TraceStatus.OK
        self._error_type: str | None = None

    @property
    def span_id(self) -> str:
        return self._span_id

    def set_metadata(self, **metadata: Any) -> None:
        self._metadata.update(metadata)


class LocalTraceCollector:
    def __init__(self, *, trace_id: str | None = None, run_id: str | None = None) -> None:
        self.trace_id = trace_id or f"local-trace-{uuid4()}"
        self.run_id = run_id
        self._events: list[TraceEvent] = []
        self._next_span_number = 1

    @contextmanager
    def capture_span(
        self,
        operation_name: TraceOperation | str,
        *,
        parent_span_id: str | None = None,
        run_id: str | UUID | None = None,
        metadata: Mapping[str, Any] | None = None,
    ) -> Iterator[LocalTraceSpan]:
        started = perf_counter()
        span_id = f"span-{self._next_span_number:04d}"
        self._next_span_number += 1
        normalized_operation_name = operation_name_value(operation_name)
        event = TraceEvent(
            trace_id=self.trace_id,
            span_id=span_id,
            parent_span_id=parent_span_id,
            run_id=str(run_id) if run_id is not None else self.run_id,
            operation_name=normalized_operation_name,
            status=TraceStatus.OK,
            latency_ms=0.0,
            error_type=None,
            metadata=redact_trace_metadata(metadata or {}),
        )
        self._events.append(event)
        event_index = len(self._events) - 1
        span = LocalTraceSpan(
            collector=self,
            event_index=event_index,
            span_id=span_id,
            metadata=metadata,
        )

        try:
            yield span
        except Exception as exc:
            span._status = TraceStatus.ERROR
            span._error_type = type(exc).__name__
            raise
        finally:
            self._events[event_index] = replace(
                self._events[event_index],
                status=span._status,
                latency_ms=round((perf_counter() - started) * 1000, 3),
                error_type=span._error_type,
                metadata=redact_trace_metadata(span._metadata),
            )

    @property
    def events(self) -> tuple[TraceEvent, ...]:
        return tuple(self._events)

    def as_summary(self) -> dict[str, object]:
        events = [event.as_dict() for event in self._events]
        return {
            "trace_id": self.trace_id,
            "run_id": self.run_id,
            "event_count": len(events),
            "operations": [event["operation_name"] for event in events],
            "errors": [
                {
                    "operation_name": event["operation_name"],
                    "error_type": event["error_type"],
                }
                for event in events
                if event["status"] == TraceStatus.ERROR.value
            ],
            "events": events,
        }


@contextmanager
def capture_optional_span(
    collector: LocalTraceCollector | None,
    operation_name: TraceOperation | str,
    *,
    parent_span_id: str | None = None,
    run_id: str | UUID | None = None,
    metadata: Mapping[str, Any] | None = None,
) -> Iterator[LocalTraceSpan | None]:
    if collector is None:
        yield None
        return

    with collector.capture_span(
        operation_name,
        parent_span_id=parent_span_id,
        run_id=run_id,
        metadata=metadata,
    ) as span:
        yield span


def redact_trace_metadata(metadata: Mapping[str, Any]) -> dict[str, TraceMetadataValue]:
    return {str(key): redact_trace_value(str(key), value) for key, value in metadata.items()}


def redact_trace_value(key: str, value: Any) -> TraceMetadataValue:
    normalized_key = key.lower()
    if is_sensitive_key(normalized_key):
        return REDACTED
    if should_fingerprint_key(normalized_key) and isinstance(value, str):
        return text_fingerprint(value)
    if isinstance(value, Mapping):
        return redact_trace_metadata(value)
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, StrEnum):
        return value.value
    if isinstance(value, tuple | list | set | frozenset):
        return [redact_trace_value(key, item) for item in value]
    if isinstance(value, str):
        if len(value) > MAX_INLINE_STRING_LENGTH:
            return text_fingerprint(value)
        return value
    if isinstance(value, int | float | bool) or value is None:
        return value
    return str(value)


def is_sensitive_key(normalized_key: str) -> bool:
    return any(part in normalized_key for part in SENSITIVE_KEY_PARTS)


def should_fingerprint_key(normalized_key: str) -> bool:
    return normalized_key in FINGERPRINT_KEYS


def text_fingerprint(text: str) -> dict[str, object]:
    normalized = " ".join(text.split())
    return {
        "sha256": hashlib.sha256(normalized.encode("utf-8")).hexdigest(),
        "char_count": len(text),
        "redacted": True,
    }


def operation_name_value(operation_name: TraceOperation | str) -> str:
    if isinstance(operation_name, TraceOperation):
        return operation_name.value
    return str(operation_name)


def workflow_node_operation(node_name: str) -> str:
    return f"risk_investigation.node.{node_name}"
