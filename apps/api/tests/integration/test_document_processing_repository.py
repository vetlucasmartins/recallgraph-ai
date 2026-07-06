import os
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from recallgraph_api.database import create_session_factory
from recallgraph_api.documents.persistence import DocumentProcessingRepository
from recallgraph_api.documents.processing import DocumentProcessingService
from recallgraph_api.documents.storage import InMemoryObjectStore
from recallgraph_api.models import DocumentAsset, DocumentChunk, SourceRecord
from recallgraph_api.settings import Settings

pytestmark = pytest.mark.integration

FIXTURE_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "documents"
RETRIEVED_AT = datetime(2026, 7, 2, 12, 0, tzinfo=UTC)
SAMPLE_PDF = (FIXTURE_DIR / "sample_recall_notice.pdf").read_bytes()


@pytest.mark.skipif(
    os.environ.get("RUN_DATABASE_SMOKE") != "1",
    reason="set RUN_DATABASE_SMOKE=1 and DATABASE_URL after running migrations",
)
async def test_uploaded_document_persistence_is_idempotent() -> None:
    settings = Settings(_env_file=None)
    session_factory = create_session_factory(settings)
    service = DocumentProcessingService(object_store=InMemoryObjectStore())
    content = SAMPLE_PDF + f"\n% smoke-run {uuid4()}".encode("ascii")
    processed = service.process_upload(
        original_file_name="sample_recall_notice.pdf",
        content_type="application/pdf",
        content=content,
        retrieved_at=RETRIEVED_AT,
    )

    async with session_factory() as session:
        repository = DocumentProcessingRepository(session)
        first_result = await repository.persist_processed_upload(processed)
        await session.commit()

        second_result = await repository.persist_processed_upload(processed)
        await session.commit()

        source_count = await session.scalar(
            select(func.count())
            .select_from(SourceRecord)
            .where(
                SourceRecord.source_system == "upload",
                SourceRecord.content_hash == processed.content_hash,
            )
        )
        asset_count = await session.scalar(
            select(func.count())
            .select_from(DocumentAsset)
            .where(DocumentAsset.content_hash == processed.content_hash)
        )
        chunk_count = await session.scalar(
            select(func.count())
            .select_from(DocumentChunk)
            .where(DocumentChunk.document_asset_id == first_result.document_asset.id)
        )

    assert first_result.chunks_created == 2
    assert second_result.chunks_created == 0
    assert source_count == 1
    assert asset_count == 1
    assert chunk_count == 2
