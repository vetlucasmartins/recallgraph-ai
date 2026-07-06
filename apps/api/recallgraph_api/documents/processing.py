from __future__ import annotations

from datetime import UTC, datetime

from recallgraph_api.documents.chunking import build_document_chunks
from recallgraph_api.documents.contracts import ProcessedDocumentUpload
from recallgraph_api.documents.parsing import SimpleDocumentParser
from recallgraph_api.documents.storage import ObjectStore
from recallgraph_api.documents.validation import (
    build_upload_object_uri,
    compute_content_hash,
    validate_uploaded_file,
)
from recallgraph_api.settings import Settings, get_settings


class DocumentProcessingService:
    def __init__(
        self,
        *,
        object_store: ObjectStore,
        parser: SimpleDocumentParser | None = None,
        settings: Settings | None = None,
    ) -> None:
        self._object_store = object_store
        self._parser = parser or SimpleDocumentParser()
        self._settings = settings or get_settings()

    def process_upload(
        self,
        *,
        original_file_name: str,
        content_type: str,
        content: bytes,
        retrieved_at: datetime | None = None,
    ) -> ProcessedDocumentUpload:
        timestamp = retrieved_at or datetime.now(tz=UTC)
        validation = validate_uploaded_file(
            original_file_name=original_file_name,
            content_type=content_type,
            content=content,
        )
        if validation.file_type is None:
            raise AssertionError("accepted validation must include a file type")

        content_hash = compute_content_hash(content)
        object_uri = build_upload_object_uri(
            bucket=self._settings.s3_bucket_raw,
            file_type=validation.file_type,
            retrieved_at=timestamp,
            content_hash=content_hash,
        )
        self._object_store.put_bytes(
            object_uri=object_uri,
            content=content,
            content_type=validation.content_type,
        )

        parse_result = self._parser.parse(
            original_file_name=validation.original_file_name,
            file_type=validation.file_type,
            content=content,
            validation=validation,
        )
        chunks = build_document_chunks(content_hash=content_hash, pages=parse_result.pages)

        return ProcessedDocumentUpload(
            original_file_name=validation.original_file_name,
            accepted_file_type=validation.file_type,
            content_type=validation.content_type,
            byte_size=validation.byte_size,
            content_hash=content_hash,
            object_uri=object_uri,
            retrieved_at=timestamp,
            validation=validation,
            parser_status=parse_result.status,
            pages=parse_result.pages,
            chunks=chunks,
            metadata={
                **parse_result.metadata,
                "source_system": "upload",
                "text_trust": "untrusted_upload",
            },
        )

