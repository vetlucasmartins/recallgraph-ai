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
    format_labeled_description,
    parse_compact_date,
    slugify,
)


class CPSCRecallConnector:
    source_name = "cpsc_recalls"
    source_system = "cpsc"
    cursor_type = PaginationCursor
    rate_policy = RatePolicy(requests_per_minute=60, burst=1)

    _base_url = "https://www.saferproducts.gov/RestWebServices/Recall"
    _default_page_size = 25
    _raw_bucket = "recallgraph-raw"
    _terms_note = "CPSC public recall API data; fixture tests do not call the live API."

    def build_request(
        self,
        window: FetchWindow,
        cursor: PaginationCursor | None = None,
    ) -> ConnectorFetchRequest:
        active_cursor = cursor or PaginationCursor()
        page_number = (active_cursor.offset // self._default_page_size) + 1
        return ConnectorFetchRequest(
            url=self._base_url,
            params={
                "format": "json",
                "RecallDateStart": f"{window.start:%Y-%m-%d}",
                "RecallDateEnd": f"{window.end:%Y-%m-%d}",
                "PageSize": str(self._default_page_size),
                "PageNumber": str(page_number),
            },
            cursor=active_cursor,
        )

    def parse_records(
        self,
        payload: dict[str, Any],
        retrieved_at: datetime,
    ) -> list[NormalizedRecallRecord]:
        raw_results = payload.get("results", payload.get("Results", []))
        if isinstance(raw_results, dict):
            raw_results = raw_results.get("Recall", [])
        records = []
        for raw_record in raw_results:
            if isinstance(raw_record, dict):
                records.append(self._normalize_record(raw_record, retrieved_at))
        return records

    def _normalize_record(
        self,
        raw_record: dict[str, Any],
        retrieved_at: datetime,
    ) -> NormalizedRecallRecord:
        recall_id = clean_text(raw_record.get("RecallID"))
        recall_number = clean_text(raw_record.get("RecallNumber"))
        source_record_id = recall_id or recall_number or compute_content_hash(raw_record)[:16]
        content_hash = compute_content_hash(raw_record)

        manufacturer = _first_dict(raw_record.get("Manufacturers"))
        product = _first_dict(raw_record.get("Products"))
        hazard = _first_dict(raw_record.get("Hazards"))
        remedy = _first_dict(raw_record.get("Remedies"))

        company_name = clean_text(manufacturer.get("Name")) or "Unknown CPSC manufacturer"
        company_source_id = clean_text(manufacturer.get("CompanyID"))
        product_name = (
            clean_text(product.get("Name"))
            or clean_text(raw_record.get("Title"))
            or "Unknown CPSC product"
        )
        source_url = (
            clean_text(raw_record.get("URL"))
            or f"{self._base_url}?RecallID={source_record_id}"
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
                "recall_number": recall_number,
                "recall_date": clean_text(raw_record.get("RecallDate")),
            },
        )
        company = NormalizedCompany(
            canonical_name=company_name,
            source_system=self.source_system,
            external_id=(
                f"{self.source_system}:{company_source_id}"
                if company_source_id
                else f"{self.source_system}:{slugify(company_name)}"
            ),
            metadata={"raw_manufacturer": manufacturer},
        )
        normalized_product = NormalizedProduct(
            name=product_name,
            product_category="consumer_product",
            model_number=clean_text(product.get("Model")),
            metadata={
                "description": clean_text(product.get("Description")),
                "raw_product": product,
            },
        )
        recall = NormalizedRecallEvent(
            event_key=source_record_id,
            source_system=self.source_system,
            title=clean_text(raw_record.get("Title")) or product_name,
            hazard=format_labeled_description(hazard.get("Name"), hazard.get("Description")),
            remedy=format_labeled_description(remedy.get("Name"), remedy.get("Description")),
            event_date=parse_compact_date(raw_record.get("RecallDate")),
            jurisdiction="United States",
            severity=None,
            metadata={
                "recall_number": recall_number,
                "description": clean_text(raw_record.get("Description")),
            },
        )
        return NormalizedRecallRecord(
            source=source,
            company=company,
            product=normalized_product,
            recall=recall,
            raw_payload=raw_record,
        )


def _first_dict(value: object) -> dict[str, Any]:
    if isinstance(value, list) and value and isinstance(value[0], dict):
        return value[0]
    if isinstance(value, dict):
        return value
    return {}
