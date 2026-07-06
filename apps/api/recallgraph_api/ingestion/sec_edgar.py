from __future__ import annotations

from datetime import datetime
from typing import Any

from recallgraph_api.ingestion.contracts import (
    ConnectorFetchRequest,
    FetchWindow,
    NormalizedCompany,
    NormalizedSecFiling,
    NormalizedSecFilingRecord,
    PaginationCursor,
    RatePolicy,
    RawPayloadMetadata,
    build_idempotency_key,
    build_raw_object_uri,
    clean_text,
    compute_content_hash,
    parse_compact_date,
)
from recallgraph_api.observability.traces import (
    LocalTraceCollector,
    TraceOperation,
    capture_optional_span,
)


class SecCompanySubmissionsConnector:
    source_name = "sec_company_submissions"
    source_system = "sec_edgar"
    cursor_type = PaginationCursor
    rate_policy = RatePolicy(requests_per_minute=600, burst=10)

    _base_url = "https://data.sec.gov/submissions"
    _archive_base_url = "https://www.sec.gov/Archives/edgar/data"
    _raw_bucket = "recallgraph-raw"
    _terms_note = (
        "SEC EDGAR public submissions data; fair access requires a declared User-Agent. "
        "Fixture tests do not call the live API."
    )

    def __init__(self, *, cik: str, user_agent: str | None = None) -> None:
        self._cik = normalize_cik(cik)
        self._user_agent = clean_text(user_agent)

    def build_request(
        self,
        window: FetchWindow,
        cursor: PaginationCursor | None = None,
    ) -> ConnectorFetchRequest:
        del window
        active_cursor = cursor or PaginationCursor()
        headers = {"User-Agent": self._user_agent} if self._user_agent else {}
        return ConnectorFetchRequest(
            url=f"{self._base_url}/CIK{self._cik}.json",
            params={},
            cursor=active_cursor,
            headers=headers,
        )

    def parse_records(
        self,
        payload: dict[str, Any],
        retrieved_at: datetime,
        trace_collector: LocalTraceCollector | None = None,
    ) -> list[NormalizedSecFilingRecord]:
        with capture_optional_span(
            trace_collector,
            TraceOperation.INGESTION_PARSE,
            metadata={
                "source_system": self.source_system,
                "connector": self.source_name,
                "cik": self._cik,
                "record_count": _recent_filing_count(payload),
            },
        ) as span:
            records = self._parse_records(payload, retrieved_at)
            if span is not None:
                span.set_metadata(
                    parsed_count=len(records),
                    source_record_ids=tuple(record.source.source_record_id for record in records),
                )
            return records

    def _parse_records(
        self,
        payload: dict[str, Any],
        retrieved_at: datetime,
    ) -> list[NormalizedSecFilingRecord]:
        company_name = clean_text(payload.get("name")) or "Unknown SEC filer"
        cik = normalize_cik(payload.get("cik") or self._cik)
        recent = payload.get("filings", {}).get("recent", {})
        if not isinstance(recent, dict):
            return []

        records: list[NormalizedSecFilingRecord] = []
        for index, accession_number in enumerate(_list_value(recent, "accessionNumber")):
            clean_accession = clean_text(accession_number)
            if clean_accession is None:
                continue
            raw_filing = _raw_filing_payload(payload, recent, index)
            records.append(
                self._normalize_filing(
                    raw_filing=raw_filing,
                    company_name=company_name,
                    cik=cik,
                    retrieved_at=retrieved_at,
                )
            )
        return records

    def _normalize_filing(
        self,
        *,
        raw_filing: dict[str, Any],
        company_name: str,
        cik: str,
        retrieved_at: datetime,
    ) -> NormalizedSecFilingRecord:
        accession_number = clean_text(raw_filing.get("accessionNumber")) or compute_content_hash(
            raw_filing
        )[:16]
        primary_document = clean_text(raw_filing.get("primaryDocument"))
        source_record_id = f"CIK{cik}:{accession_number}"
        source_url = build_sec_archive_url(
            cik=cik,
            accession_number=accession_number,
            primary_document=primary_document,
        )
        content_hash = compute_content_hash(raw_filing)

        source = RawPayloadMetadata(
            source_name=self.source_name,
            source_system=self.source_system,
            source_record_id=source_record_id,
            source_url=source_url,
            raw_object_uri=build_raw_object_uri(
                bucket=self._raw_bucket,
                source_system=self.source_system,
                retrieved_at=retrieved_at,
                content_hash=content_hash,
            ),
            content_hash=content_hash,
            idempotency_key=build_idempotency_key(
                self.source_system,
                source_record_id,
                content_hash,
            ),
            retrieved_at=retrieved_at,
            license_or_terms_note=self._terms_note,
            metadata={
                "connector": self.source_name,
                "cik": cik,
                "accession_number": accession_number,
                "form_type": clean_text(raw_filing.get("form")),
                "filing_date": clean_text(raw_filing.get("filingDate")),
                "report_date": clean_text(raw_filing.get("reportDate")),
                "requires_sec_user_agent": True,
                "fair_access_policy": "max_10_requests_per_second_with_declared_user_agent",
            },
        )
        company = NormalizedCompany(
            canonical_name=company_name,
            source_system=self.source_system,
            external_id=f"{self.source_system}:cik:{cik}",
            metadata={
                "cik": cik,
                "tickers": _string_list(raw_filing.get("tickers")),
                "exchanges": _string_list(raw_filing.get("exchanges")),
                "sic": clean_text(raw_filing.get("sic")),
                "sic_description": clean_text(raw_filing.get("sicDescription")),
                "entity_type": clean_text(raw_filing.get("entityType")),
                "source_confidence": 0.9,
            },
        )
        filing = NormalizedSecFiling(
            accession_number=accession_number,
            cik=cik,
            company_name=company_name,
            form_type=clean_text(raw_filing.get("form")) or "unknown",
            filing_date=parse_compact_date(raw_filing.get("filingDate")),
            report_date=parse_compact_date(raw_filing.get("reportDate")),
            primary_document=primary_document,
            primary_doc_description=clean_text(raw_filing.get("primaryDocDescription")),
            source_url=source_url,
            metadata={
                "items": clean_text(raw_filing.get("items")),
                "size": raw_filing.get("size"),
            },
        )
        return NormalizedSecFilingRecord(
            source=source,
            company=company,
            filing=filing,
            raw_payload=raw_filing,
        )


def normalize_cik(value: object) -> str:
    text = clean_text(value)
    if text is None:
        raise ValueError("SEC CIK must not be blank")
    digits = "".join(character for character in text if character.isdigit())
    if not digits:
        raise ValueError("SEC CIK must contain digits")
    return digits.zfill(10)


def build_sec_archive_url(
    *,
    cik: str,
    accession_number: str,
    primary_document: str | None,
) -> str | None:
    if primary_document is None:
        return None
    cik_without_padding = str(int(cik))
    accession_path = accession_number.replace("-", "")
    return (
        f"{SecCompanySubmissionsConnector._archive_base_url}/"
        f"{cik_without_padding}/{accession_path}/{primary_document}"
    )


def _recent_filing_count(payload: dict[str, Any]) -> int:
    recent = payload.get("filings", {}).get("recent", {})
    if not isinstance(recent, dict):
        return 0
    return len(_list_value(recent, "accessionNumber"))


def _raw_filing_payload(
    payload: dict[str, Any],
    recent: dict[str, Any],
    index: int,
) -> dict[str, Any]:
    raw_filing = {
        "cik": normalize_cik(payload.get("cik")),
        "name": clean_text(payload.get("name")),
        "entityType": clean_text(payload.get("entityType")),
        "sic": clean_text(payload.get("sic")),
        "sicDescription": clean_text(payload.get("sicDescription")),
        "tickers": _string_list(payload.get("tickers")),
        "exchanges": _string_list(payload.get("exchanges")),
    }
    for key, values in recent.items():
        if isinstance(values, list) and index < len(values):
            raw_filing[key] = values[index]
    return raw_filing


def _list_value(payload: dict[str, Any], key: str) -> list[Any]:
    value = payload.get(key, [])
    return value if isinstance(value, list) else []


def _string_list(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    return [item for item in (clean_text(item) for item in value) if item is not None]
