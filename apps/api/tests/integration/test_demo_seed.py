import os

import pytest
from sqlalchemy import func, select

from recallgraph_api.database import create_session_factory
from recallgraph_api.demo.seed import seed_demo_data
from recallgraph_api.documents.storage import InMemoryObjectStore
from recallgraph_api.models import DocumentChunk, SourceRecord
from recallgraph_api.settings import Settings

pytestmark = pytest.mark.integration


@pytest.mark.skipif(
    os.environ.get("RUN_DATABASE_SMOKE") != "1",
    reason="set RUN_DATABASE_SMOKE=1 and DATABASE_URL after running migrations",
)
async def test_demo_seed_is_idempotent_and_indexes_upload_fixture() -> None:
    settings = Settings(_env_file=None)
    session_factory = create_session_factory(settings)

    async with session_factory() as session:
        first_result = await seed_demo_data(
            session=session,
            object_store=InMemoryObjectStore(),
            settings=settings,
            reset_local_demo_data=True,
        )
        await session.commit()

        second_result = await seed_demo_data(
            session=session,
            object_store=InMemoryObjectStore(),
            settings=settings,
        )
        await session.commit()

        source_count = await session.scalar(
            select(func.count()).select_from(SourceRecord).where(
                SourceRecord.source_record_id.in_(
                    [
                        "device:94567",
                        "device:94568",
                        "100001",
                        "100002",
                        f"upload:{first_result.upload.content_hash}",
                    ]
                ),
            )
        )
        upload_chunk_count = await session.scalar(
            select(func.count()).select_from(DocumentChunk).join(
                SourceRecord,
                SourceRecord.id == DocumentChunk.source_record_id,
            ).where(
                SourceRecord.source_system == "upload",
                SourceRecord.content_hash == first_result.upload.content_hash,
            )
        )
        embedded_upload_chunk_count = await session.scalar(
            select(func.count()).select_from(DocumentChunk).join(
                SourceRecord,
                SourceRecord.id == DocumentChunk.source_record_id,
            ).where(
                SourceRecord.source_system == "upload",
                SourceRecord.content_hash == first_result.upload.content_hash,
                DocumentChunk.embedding_model.is_not(None),
            )
        )

    assert first_result.reset is not None
    assert first_result.recall.records_seen == 4
    assert first_result.recall.source_records_created == 4
    assert first_result.upload.source_record_created is True
    assert first_result.upload.chunks_created == 2
    assert first_result.embedding.embedded_count == 2
    assert first_result.embedding.failed_count == 0

    assert second_result.recall.records_seen == 4
    assert second_result.recall.source_records_created == 0
    assert second_result.upload.source_record_created is False
    assert second_result.upload.chunks_created == 0
    assert second_result.embedding.embedded_count == 0
    assert second_result.embedding.skipped_count == 2

    assert source_count == 5
    assert upload_chunk_count == 2
    assert embedded_upload_chunk_count == 2
