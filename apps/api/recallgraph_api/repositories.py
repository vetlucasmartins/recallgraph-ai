from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from recallgraph_api.models import SourceRecord


@dataclass(frozen=True, slots=True)
class SourceRecordCreate:
    source_system: str
    source_record_id: str
    content_hash: str
    source_url: str | None = None
    raw_object_uri: str | None = None
    license_or_terms_note: str | None = None
    record_metadata: dict[str, Any] | None = None


class SourceRecordRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, payload: SourceRecordCreate) -> SourceRecord:
        source_record = SourceRecord(
            source_system=payload.source_system,
            source_record_id=payload.source_record_id,
            source_url=payload.source_url,
            raw_object_uri=payload.raw_object_uri,
            content_hash=payload.content_hash,
            license_or_terms_note=payload.license_or_terms_note,
            record_metadata=payload.record_metadata or {},
        )
        self._session.add(source_record)
        await self._session.flush()
        await self._session.refresh(source_record)
        return source_record

    async def get(self, source_record_id: UUID) -> SourceRecord | None:
        result = await self._session.execute(
            select(SourceRecord).where(SourceRecord.id == source_record_id)
        )
        return result.scalar_one_or_none()
