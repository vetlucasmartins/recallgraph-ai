import os
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import select

from recallgraph_api.database import create_session_factory
from recallgraph_api.models import DocumentAsset, DocumentChunk, SourceRecord
from recallgraph_api.retrieval.contracts import RetrievalFilters
from recallgraph_api.retrieval.embeddings import DeterministicLocalEmbeddingAdapter
from recallgraph_api.retrieval.persistence import DocumentChunkEmbeddingRepository
from recallgraph_api.retrieval.search import DocumentChunkRetrievalRepository
from recallgraph_api.settings import Settings

pytestmark = pytest.mark.integration

RETRIEVED_AT = datetime(2026, 7, 2, 12, 0, tzinfo=UTC)


@pytest.mark.skipif(
    os.environ.get("RUN_DATABASE_SMOKE") != "1",
    reason="set RUN_DATABASE_SMOKE=1 and DATABASE_URL after running migrations",
)
async def test_document_chunk_embedding_persistence_skips_unchanged_rows() -> None:
    settings = Settings(_env_file=None)
    session_factory = create_session_factory(settings)
    adapter = DeterministicLocalEmbeddingAdapter()

    async with session_factory() as session:
        source_record, document_asset = await create_retrieval_fixture_source(session)
        chunk = DocumentChunk(
            document_asset_id=document_asset.id,
            source_record_id=source_record.id,
            chunk_key=f"chunk-{uuid4()}",
            text_content="Battery overheating recall notice for a rechargeable product.",
            page_number=1,
            record_metadata={"fixture": "retrieval"},
        )
        session.add(chunk)
        await session.flush()

        repository = DocumentChunkEmbeddingRepository(session)
        first_result = await repository.embed_document_chunks(adapter=adapter)
        second_result = await repository.embed_document_chunks(adapter=adapter)
        await session.commit()

        persisted_chunk = await session.scalar(
            select(DocumentChunk).where(DocumentChunk.id == chunk.id)
        )

    assert first_result.embedded_count >= 1
    assert second_result.skipped_count >= 1
    assert persisted_chunk is not None
    assert persisted_chunk.embedding_model == adapter.model_name
    assert persisted_chunk.embedding_model_version == adapter.model_version
    assert persisted_chunk.embedding_dim == adapter.dimension
    assert persisted_chunk.embedding_input_hash is not None


@pytest.mark.skipif(
    os.environ.get("RUN_DATABASE_SMOKE") != "1",
    reason="set RUN_DATABASE_SMOKE=1 and DATABASE_URL after running migrations",
)
async def test_vector_retrieval_orders_small_fixture_corpus() -> None:
    settings = Settings(_env_file=None)
    session_factory = create_session_factory(settings)
    adapter = DeterministicLocalEmbeddingAdapter()

    async with session_factory() as session:
        source_record, document_asset = await create_retrieval_fixture_source(session)
        expected_chunk_id = await add_chunk(
            session,
            source_record=source_record,
            document_asset=document_asset,
            text="Lithium battery overheating recall with burn hazard and replacement remedy.",
            page_number=1,
        )
        await add_chunk(
            session,
            source_record=source_record,
            document_asset=document_asset,
            text="Packaging label includes importer address and routine contact details.",
            page_number=2,
        )

        embedding_repository = DocumentChunkEmbeddingRepository(session)
        await embedding_repository.embed_document_chunks(adapter=adapter)
        await session.commit()

        query_embedding = adapter.embed("battery overheating hazard").vector
        retrieval_repository = DocumentChunkRetrievalRepository(session)
        results = await retrieval_repository.search_by_vector(
            query_embedding=query_embedding,
            filters=RetrievalFilters(
                source_systems=("upload",),
                source_record_ids=(source_record.id,),
            ),
            top_k=2,
        )

    assert results
    assert results[0].chunk_id == expected_chunk_id
    assert results[0].source_record_id == source_record.id
    assert results[0].document_asset_id == document_asset.id
    assert results[0].page_number == 1
    assert results[0].distance <= results[-1].distance
    assert results[0].citation_metadata["source_system"] == "upload"
    assert results[0].citation_metadata["page_number"] == 1


@pytest.mark.skipif(
    os.environ.get("RUN_DATABASE_SMOKE") != "1",
    reason="set RUN_DATABASE_SMOKE=1 and DATABASE_URL after running migrations",
)
async def test_lexical_retrieval_uses_postgres_full_text_search_path() -> None:
    settings = Settings(_env_file=None)
    session_factory = create_session_factory(settings)

    async with session_factory() as session:
        source_record, document_asset = await create_retrieval_fixture_source(session)
        expected_chunk_id = await add_chunk(
            session,
            source_record=source_record,
            document_asset=document_asset,
            text="Lithium battery overheating recall with burn hazard and replacement remedy.",
            page_number=1,
        )
        await add_chunk(
            session,
            source_record=source_record,
            document_asset=document_asset,
            text="Packaging label includes importer address and routine contact details.",
            page_number=2,
        )
        await session.commit()

        retrieval_repository = DocumentChunkRetrievalRepository(session)
        results = await retrieval_repository.search_by_lexical(
            query="battery overheating remedy",
            filters=RetrievalFilters(
                source_systems=("upload",),
                source_record_ids=(source_record.id,),
            ),
            top_k=2,
        )

    assert results
    assert results[0].chunk_id == expected_chunk_id
    assert results[0].score > 0
    assert results[0].source_record_id == source_record.id
    assert results[0].document_asset_id == document_asset.id
    assert results[0].page_number == 1
    assert results[0].citation_metadata["source_system"] == "upload"
    assert results[0].citation_metadata["page_number"] == 1


async def create_retrieval_fixture_source(session) -> tuple[SourceRecord, DocumentAsset]:
    content_hash = uuid4().hex
    source_record = SourceRecord(
        source_system="upload",
        source_record_id=f"upload:{content_hash}",
        source_url=f"s3://recallgraph-raw/upload/{content_hash}.pdf",
        raw_object_uri=f"s3://recallgraph-raw/upload/{content_hash}.pdf",
        content_hash=content_hash,
        retrieved_at=RETRIEVED_AT,
        license_or_terms_note="local smoke data",
        record_metadata={"fixture": "retrieval"},
    )
    session.add(source_record)
    await session.flush()

    document_asset = DocumentAsset(
        source_record_id=source_record.id,
        storage_uri=source_record.raw_object_uri,
        content_type="application/pdf",
        content_hash=content_hash,
        file_name="retrieval-smoke.pdf",
        byte_size=1024,
        status="parsed",
        record_metadata={"fixture": "retrieval"},
    )
    session.add(document_asset)
    await session.flush()
    return source_record, document_asset


async def add_chunk(
    session,
    *,
    source_record: SourceRecord,
    document_asset: DocumentAsset,
    text: str,
    page_number: int,
):
    chunk = DocumentChunk(
        document_asset_id=document_asset.id,
        source_record_id=source_record.id,
        chunk_key=f"chunk-{uuid4()}",
        text_content=text,
        page_number=page_number,
        record_metadata={"fixture": "retrieval", "page_number": page_number},
    )
    session.add(chunk)
    await session.flush()
    return chunk.id
