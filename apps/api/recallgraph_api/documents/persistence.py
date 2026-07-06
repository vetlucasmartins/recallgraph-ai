from __future__ import annotations

from dataclasses import asdict, dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from recallgraph_api.documents.contracts import ProcessedDocumentUpload
from recallgraph_api.models import DocumentAsset, DocumentChunk, SourceRecord


@dataclass(frozen=True, slots=True)
class DocumentPersistenceResult:
    source_record: SourceRecord
    document_asset: DocumentAsset
    source_record_created: bool
    document_asset_created: bool
    chunks_created: int


class DocumentProcessingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def persist_processed_upload(
        self,
        processed: ProcessedDocumentUpload,
    ) -> DocumentPersistenceResult:
        source_record, source_record_created = await self._get_or_create_source_record(processed)
        document_asset, document_asset_created = await self._get_or_create_document_asset(
            processed=processed,
            source_record=source_record,
        )
        chunks_created = await self._create_missing_chunks(
            processed=processed,
            source_record=source_record,
            document_asset=document_asset,
        )

        return DocumentPersistenceResult(
            source_record=source_record,
            document_asset=document_asset,
            source_record_created=source_record_created,
            document_asset_created=document_asset_created,
            chunks_created=chunks_created,
        )

    async def _get_or_create_source_record(
        self,
        processed: ProcessedDocumentUpload,
    ) -> tuple[SourceRecord, bool]:
        source_record_id = build_upload_source_record_id(processed.content_hash)
        existing = await self._session.scalar(
            select(SourceRecord).where(
                SourceRecord.source_system == "upload",
                SourceRecord.source_record_id == source_record_id,
                SourceRecord.content_hash == processed.content_hash,
            )
        )
        if existing is not None:
            return existing, False

        source_record = SourceRecord(
            source_system="upload",
            source_record_id=source_record_id,
            source_url=processed.object_uri,
            raw_object_uri=processed.object_uri,
            content_hash=processed.content_hash,
            retrieved_at=processed.retrieved_at,
            license_or_terms_note="User-uploaded local demo document.",
            record_metadata=upload_metadata(processed),
        )
        self._session.add(source_record)
        await self._session.flush()
        return source_record, True

    async def _get_or_create_document_asset(
        self,
        *,
        processed: ProcessedDocumentUpload,
        source_record: SourceRecord,
    ) -> tuple[DocumentAsset, bool]:
        existing = await self._session.scalar(
            select(DocumentAsset).where(DocumentAsset.content_hash == processed.content_hash)
        )
        if existing is not None:
            return existing, False

        document_asset = DocumentAsset(
            source_record_id=source_record.id,
            storage_uri=processed.object_uri,
            content_type=processed.content_type,
            content_hash=processed.content_hash,
            file_name=processed.original_file_name,
            byte_size=processed.byte_size,
            status=processed.parser_status.value,
            record_metadata=upload_metadata(processed),
        )
        self._session.add(document_asset)
        await self._session.flush()
        return document_asset, True

    async def _create_missing_chunks(
        self,
        *,
        processed: ProcessedDocumentUpload,
        source_record: SourceRecord,
        document_asset: DocumentAsset,
    ) -> int:
        if not processed.chunks:
            return 0

        chunk_keys = [chunk.chunk_key for chunk in processed.chunks]
        existing_keys = set(
            await self._session.scalars(
                select(DocumentChunk.chunk_key).where(
                    DocumentChunk.document_asset_id == document_asset.id,
                    DocumentChunk.chunk_key.in_(chunk_keys),
                )
            )
        )
        chunks_created = 0
        for chunk in processed.chunks:
            if chunk.chunk_key in existing_keys:
                continue
            self._session.add(
                DocumentChunk(
                    document_asset_id=document_asset.id,
                    source_record_id=source_record.id,
                    chunk_key=chunk.chunk_key,
                    text_content=chunk.text,
                    page_number=chunk.page_number,
                    record_metadata=chunk.metadata,
                )
            )
            chunks_created += 1
        await self._session.flush()
        return chunks_created


def build_upload_source_record_id(content_hash: str) -> str:
    return f"upload:{content_hash}"


def upload_metadata(processed: ProcessedDocumentUpload) -> dict[str, object]:
    validation = asdict(processed.validation)
    validation["file_type"] = (
        processed.validation.file_type.value if processed.validation.file_type else None
    )
    return {
        "original_file_name": processed.original_file_name,
        "accepted_file_type": processed.accepted_file_type.value,
        "byte_size": processed.byte_size,
        "validation_result": validation,
        "parser_status": processed.parser_status.value,
        "page_count": len(processed.pages),
        "chunk_count": len(processed.chunks),
        "object_uri": processed.object_uri,
        "text_trust": "untrusted_upload",
        **processed.metadata,
    }
