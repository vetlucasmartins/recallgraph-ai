from __future__ import annotations

from datetime import datetime
from typing import Any

from recallgraph_api.ingestion.contracts import (
    ConnectorFetchRequest,
    FetchWindow,
    NormalizedCompany,
    NormalizedProduct,
    NormalizedRecallEvent,
    NormalizedRecallRecord,
    PaginationCursor,
    RatePolicy,
    RawPayloadMetadata,
    build_idempotency_key,
    build_raw_object_uri,
    clean_text,
    compute_content_hash,
    parse_compact_date,
    slugify,
)


class OpenFDADeviceEnforcementConnector:
    source_name = "openfda_device_enforcement"
    source_system = "openfda"
    cursor_type = PaginationCursor
    rate_policy = RatePolicy(requests_per_minute=120, burst=1)

    _base_url = "https://api.fda.gov/device/enforcement.json"
    _default_limit = 100
    _raw_bucket = "recallgraph-raw"
    _terms_note = "openFDA public API data; fixture tests do not call the live API."

    def build_request(
        self,
        window: FetchWindow,
        cursor: PaginationCursor | None = None,
    ) -> ConnectorFetchRequest:
        active_cursor = cursor or PaginationCursor()
        return ConnectorFetchRequest(
            url=self._base_url,
            params={
                "search": f"report_date:[{window.start:%Y%m%d}+TO+{window.end:%Y%m%d}]",
                "limit": str(self._default_limit),
                "skip": str(active_cursor.offset),
            },
            cursor=active_cursor,
        )

    def parse_records(
        self,
        payload: dict[str, Any],
        retrieved_at: datetime,
    ) -> list[NormalizedRecallRecord]:
        records = []
        for raw_record in payload.get("results", []):
            if isinstance(raw_record, dict):
                records.append(self._normalize_record(raw_record, retrieved_at))
        return records

    def _normalize_record(
        self,
        raw_record: dict[str, Any],
        retrieved_at: datetime,
    ) -> NormalizedRecallRecord:
        event_id = clean_text(raw_record.get("event_id"))
        recall_number = clean_text(raw_record.get("recall_number"))
        source_native_id = event_id or recall_number or compute_content_hash(raw_record)[:16]
        source_record_id = f"device:{source_native_id}"
        content_hash = compute_content_hash(raw_record)

        product_name = clean_text(raw_record.get("product_description")) or "Unknown FDA product"
        company_name = clean_text(raw_record.get("recalling_firm")) or "Unknown FDA recalling firm"
        event_date = parse_compact_date(
            raw_record.get("recall_initiation_date")
        ) or parse_compact_date(raw_record.get("report_date"))
        source_url = (
            f'{self._base_url}?search=event_id:"{event_id}"' if event_id else self._base_url
        )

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
                "domain": "device",
                "recall_number": recall_number,
                "report_date": clean_text(raw_record.get("report_date")),
                "status": clean_text(raw_record.get("status")),
            },
        )

        company = NormalizedCompany(
            canonical_name=company_name,
            source_system=self.source_system,
            external_id=f"{self.source_system}:{slugify(company_name)}",
            metadata={
                "city": clean_text(raw_record.get("city")),
                "state": clean_text(raw_record.get("state")),
                "country": clean_text(raw_record.get("country")),
            },
        )
        product = NormalizedProduct(
            name=product_name,
            product_category=clean_text(raw_record.get("product_type")),
            model_number=None,
            metadata={
                "code_info": clean_text(raw_record.get("code_info")),
                "product_quantity": clean_text(raw_record.get("product_quantity")),
            },
        )
        recall = NormalizedRecallEvent(
            event_key=source_record_id,
            source_system=self.source_system,
            title=product_name,
            hazard=clean_text(raw_record.get("reason_for_recall")),
            remedy=None,
            event_date=event_date,
            jurisdiction=clean_text(raw_record.get("country")),
            severity=clean_text(raw_record.get("classification")),
            metadata={
                "recall_number": recall_number,
                "status": clean_text(raw_record.get("status")),
                "distribution_pattern": clean_text(raw_record.get("distribution_pattern")),
                "voluntary_mandated": clean_text(raw_record.get("voluntary_mandated")),
            },
        )
        return NormalizedRecallRecord(
            source=source,
            company=company,
            product=product,
            recall=recall,
            raw_payload=raw_record,
        )
