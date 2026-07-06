from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from recallgraph_api.ingestion.contracts import NormalizedRecallRecord
from recallgraph_api.models import Company, Product, RecallEvent, SourceRecord


@dataclass(frozen=True, slots=True)
class RecallIngestionResult:
    records_seen: int
    source_records_created: int
    companies_created: int
    products_created: int
    recall_events_created: int


class RecallIngestionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def persist_records(
        self,
        records: list[NormalizedRecallRecord],
    ) -> RecallIngestionResult:
        source_records_created = 0
        companies_created = 0
        products_created = 0
        recall_events_created = 0

        for record in records:
            source_record, source_created = await self._get_or_create_source_record(record)
            company, company_created = await self._get_or_create_company(record)
            product, product_created = await self._get_or_create_product(record, company)
            _, recall_created = await self._get_or_create_recall_event(
                record,
                source_record,
                company,
                product,
            )
            source_records_created += int(source_created)
            companies_created += int(company_created)
            products_created += int(product_created)
            recall_events_created += int(recall_created)

        return RecallIngestionResult(
            records_seen=len(records),
            source_records_created=source_records_created,
            companies_created=companies_created,
            products_created=products_created,
            recall_events_created=recall_events_created,
        )

    async def _get_or_create_source_record(
        self,
        record: NormalizedRecallRecord,
    ) -> tuple[SourceRecord, bool]:
        source = record.source
        existing = await self._session.scalar(
            select(SourceRecord).where(
                SourceRecord.source_system == source.source_system,
                SourceRecord.source_record_id == source.source_record_id,
                SourceRecord.content_hash == source.content_hash,
            )
        )
        if existing is not None:
            return existing, False

        source_record = SourceRecord(
            source_system=source.source_system,
            source_record_id=source.source_record_id,
            source_url=source.source_url,
            raw_object_uri=source.raw_object_uri,
            content_hash=source.content_hash,
            retrieved_at=source.retrieved_at,
            license_or_terms_note=source.license_or_terms_note,
            record_metadata={
                **source.metadata,
                "idempotency_key": source.idempotency_key,
                "raw_payload_type": "json",
            },
        )
        self._session.add(source_record)
        await self._session.flush()
        return source_record, True

    async def _get_or_create_company(
        self,
        record: NormalizedRecallRecord,
    ) -> tuple[Company, bool]:
        company = record.company
        query = select(Company).where(Company.source_system == company.source_system)
        if company.external_id is not None:
            query = query.where(Company.external_id == company.external_id)
        else:
            query = query.where(Company.canonical_name == company.canonical_name)

        existing = await self._session.scalar(query)
        if existing is not None:
            return existing, False

        company_record = Company(
            canonical_name=company.canonical_name,
            source_system=company.source_system,
            external_id=company.external_id,
            record_metadata=company.metadata,
        )
        self._session.add(company_record)
        await self._session.flush()
        return company_record, True

    async def _get_or_create_product(
        self,
        record: NormalizedRecallRecord,
        company: Company,
    ) -> tuple[Product, bool]:
        product = record.product
        existing = await self._session.scalar(
            select(Product).where(
                Product.company_id == company.id,
                Product.name == product.name,
                Product.product_category == product.product_category,
                Product.model_number == product.model_number,
            )
        )
        if existing is not None:
            return existing, False

        product_record = Product(
            company_id=company.id,
            name=product.name,
            product_category=product.product_category,
            model_number=product.model_number,
            record_metadata=product.metadata,
        )
        self._session.add(product_record)
        await self._session.flush()
        return product_record, True

    async def _get_or_create_recall_event(
        self,
        record: NormalizedRecallRecord,
        source_record: SourceRecord,
        company: Company,
        product: Product,
    ) -> tuple[RecallEvent, bool]:
        recall = record.recall
        existing = await self._session.scalar(
            select(RecallEvent).where(
                RecallEvent.source_system == recall.source_system,
                RecallEvent.event_key == recall.event_key,
            )
        )
        if existing is not None:
            return existing, False

        recall_event = RecallEvent(
            source_record_id=source_record.id,
            company_id=company.id,
            product_id=product.id,
            event_key=recall.event_key,
            source_system=recall.source_system,
            title=recall.title,
            hazard=recall.hazard,
            remedy=recall.remedy,
            event_date=recall.event_date,
            jurisdiction=recall.jurisdiction,
            severity=recall.severity,
            record_metadata=recall.metadata,
        )
        self._session.add(recall_event)
        await self._session.flush()
        return recall_event, True
