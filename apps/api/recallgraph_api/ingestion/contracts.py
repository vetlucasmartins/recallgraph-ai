from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Protocol

from recallgraph_api.observability.traces import LocalTraceCollector


@dataclass(frozen=True, slots=True)
class FetchWindow:
    start: date
    end: date


@dataclass(frozen=True, slots=True)
class PaginationCursor:
    offset: int = 0


@dataclass(frozen=True, slots=True)
class RatePolicy:
    requests_per_minute: int
    burst: int = 1


@dataclass(frozen=True, slots=True)
class ConnectorFetchRequest:
    url: str
    params: dict[str, str]
    cursor: PaginationCursor
    headers: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class RawPayloadMetadata:
    source_name: str
    source_system: str
    source_record_id: str
    source_url: str | None
    raw_object_uri: str
    content_hash: str
    idempotency_key: str
    retrieved_at: datetime
    license_or_terms_note: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class NormalizedCompany:
    canonical_name: str
    source_system: str
    external_id: str | None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class NormalizedProduct:
    name: str
    product_category: str | None
    model_number: str | None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class NormalizedRecallEvent:
    event_key: str
    source_system: str
    title: str
    hazard: str | None
    remedy: str | None
    event_date: date | None
    jurisdiction: str | None
    severity: str | None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class NormalizedRecallRecord:
    source: RawPayloadMetadata
    company: NormalizedCompany
    product: NormalizedProduct
    recall: NormalizedRecallEvent
    raw_payload: dict[str, Any]


@dataclass(frozen=True, slots=True)
class NormalizedSecFiling:
    accession_number: str
    cik: str
    company_name: str
    form_type: str
    filing_date: date | None
    report_date: date | None
    primary_document: str | None
    primary_doc_description: str | None
    source_url: str | None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class NormalizedSecFilingRecord:
    source: RawPayloadMetadata
    company: NormalizedCompany
    filing: NormalizedSecFiling
    raw_payload: dict[str, Any]


class RecallConnector(Protocol):
    source_name: str
    source_system: str
    rate_policy: RatePolicy
    cursor_type: type[PaginationCursor]

    def build_request(
        self,
        window: FetchWindow,
        cursor: PaginationCursor | None = None,
    ) -> ConnectorFetchRequest:
        raise NotImplementedError

    def parse_records(
        self,
        payload: dict[str, Any],
        retrieved_at: datetime,
        trace_collector: LocalTraceCollector | None = None,
    ) -> list[NormalizedRecallRecord]:
        raise NotImplementedError


def clean_text(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    return re.sub(r"\s+", " ", text)


def canonical_json(payload: dict[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def compute_content_hash(payload: dict[str, Any]) -> str:
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


def build_idempotency_key(source_system: str, source_record_id: str, content_hash: str) -> str:
    return f"{source_system}:{source_record_id}:{content_hash}"


def build_raw_object_uri(
    *,
    bucket: str,
    source_system: str,
    retrieved_at: datetime,
    content_hash: str,
    extension: str = "json",
) -> str:
    return (
        f"s3://{bucket}/{source_system}/"
        f"{retrieved_at:%Y/%m/%d}/{content_hash}.{extension.lstrip('.')}"
    )


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "unknown"


def parse_compact_date(value: object) -> date | None:
    text = clean_text(value)
    if text is None:
        return None
    for date_format in ("%Y%m%d", "%Y-%m-%d", "%m/%d/%Y"):
        try:
            return datetime.strptime(text, date_format).date()
        except ValueError:
            continue
    return None


def format_labeled_description(name: object, description: object) -> str | None:
    clean_name = clean_text(name)
    clean_description = clean_text(description)
    if clean_name and clean_description:
        return f"{clean_name}: {clean_description}"
    return clean_description or clean_name
