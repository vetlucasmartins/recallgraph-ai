from __future__ import annotations

import argparse
import asyncio
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from recallgraph_api.database import create_session_factory
from recallgraph_api.demo.metadata import DEMO_RETRIEVED_AT, find_project_root, load_json
from recallgraph_api.documents.persistence import (
    DocumentPersistenceResult,
    DocumentProcessingRepository,
)
from recallgraph_api.documents.processing import DocumentProcessingService
from recallgraph_api.documents.storage import Boto3ObjectStore, ObjectStore
from recallgraph_api.ingestion.cpsc import CPSCRecallConnector
from recallgraph_api.ingestion.openfda import OpenFDADeviceEnforcementConnector
from recallgraph_api.ingestion.persistence import RecallIngestionRepository, RecallIngestionResult
from recallgraph_api.models import (
    Company,
    DocumentAsset,
    DocumentChunk,
    Product,
    RecallEvent,
    SourceRecord,
)
from recallgraph_api.retrieval.embeddings import DeterministicLocalEmbeddingAdapter
from recallgraph_api.retrieval.persistence import (
    DocumentChunkEmbeddingRepository,
    EmbeddingPersistenceResult,
)
from recallgraph_api.settings import Settings, get_settings


@dataclass(frozen=True, slots=True)
class DemoUploadSeedResult:
    content_hash: str
    source_record_id: str
    document_asset_id: str
    source_record_created: bool
    document_asset_created: bool
    chunks_created: int
    chunk_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class DemoResetResult:
    source_records_deleted: int
    document_assets_deleted: int
    document_chunks_deleted: int
    companies_deleted: int
    products_deleted: int
    recall_events_deleted: int


@dataclass(frozen=True, slots=True)
class DemoSeedResult:
    reset: DemoResetResult | None
    recall: RecallIngestionResult
    upload: DemoUploadSeedResult
    embedding: EmbeddingPersistenceResult
    source_systems: tuple[str, ...]
    demo_questions: tuple[str, ...]

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


async def seed_demo_data(
    *,
    session: AsyncSession,
    object_store: ObjectStore | None = None,
    settings: Settings | None = None,
    project_root: Path | None = None,
    reset_local_demo_data: bool = False,
) -> DemoSeedResult:
    runtime_settings = settings or get_settings()
    root = project_root or find_project_root()
    fixture_dir = root / "apps" / "api" / "tests" / "fixtures"
    active_object_store = object_store or Boto3ObjectStore.from_settings(runtime_settings)

    reset_result = await reset_demo_data(session) if reset_local_demo_data else None
    recall_result = await seed_recall_fixtures(
        session=session,
        ingestion_fixture_dir=fixture_dir / "ingestion",
    )
    document_result = await seed_upload_fixture(
        session=session,
        object_store=active_object_store,
        settings=runtime_settings,
        document_fixture_dir=fixture_dir / "documents",
    )
    chunk_ids = await load_document_chunk_ids(session, document_result)
    embedding_result = await DocumentChunkEmbeddingRepository(session).embed_document_chunks(
        adapter=DeterministicLocalEmbeddingAdapter(),
        chunk_ids=chunk_ids,
    )

    return DemoSeedResult(
        reset=reset_result,
        recall=recall_result,
        upload=DemoUploadSeedResult(
            content_hash=document_result.document_asset.content_hash,
            source_record_id=str(document_result.source_record.id),
            document_asset_id=str(document_result.document_asset.id),
            source_record_created=document_result.source_record_created,
            document_asset_created=document_result.document_asset_created,
            chunks_created=document_result.chunks_created,
            chunk_ids=tuple(str(chunk_id) for chunk_id in chunk_ids),
        ),
        embedding=embedding_result,
        source_systems=("cpsc", "openfda", "upload"),
        demo_questions=(
            "What was the battery overheating hazard?",
            "What changed for the battery overheating issue?",
        ),
    )


async def reset_demo_data(session: AsyncSession) -> DemoResetResult:
    source_systems = ("openfda", "cpsc", "upload")
    recall_source_systems = ("openfda", "cpsc")
    source_ids = tuple(
        await session.scalars(
            select(SourceRecord.id).where(SourceRecord.source_system.in_(source_systems))
        )
    )
    company_ids = tuple(
        await session.scalars(
            select(Company.id).where(Company.source_system.in_(recall_source_systems))
        )
    )

    document_chunks_deleted = await execute_delete_count(
        session,
        delete(DocumentChunk).where(DocumentChunk.source_record_id.in_(source_ids)),
    )
    document_assets_deleted = await execute_delete_count(
        session,
        delete(DocumentAsset).where(DocumentAsset.source_record_id.in_(source_ids)),
    )
    recall_events_deleted = await execute_delete_count(
        session,
        delete(RecallEvent).where(RecallEvent.source_system.in_(recall_source_systems)),
    )
    products_deleted = await execute_delete_count(
        session,
        delete(Product).where(Product.company_id.in_(company_ids)),
    )
    companies_deleted = await execute_delete_count(
        session,
        delete(Company).where(Company.id.in_(company_ids)),
    )
    source_records_deleted = await execute_delete_count(
        session,
        delete(SourceRecord).where(SourceRecord.id.in_(source_ids)),
    )

    await session.flush()
    return DemoResetResult(
        source_records_deleted=source_records_deleted,
        document_assets_deleted=document_assets_deleted,
        document_chunks_deleted=document_chunks_deleted,
        companies_deleted=companies_deleted,
        products_deleted=products_deleted,
        recall_events_deleted=recall_events_deleted,
    )


async def execute_delete_count(session: AsyncSession, statement: object) -> int:
    result = await session.execute(statement)
    return int(result.rowcount or 0)


async def seed_recall_fixtures(
    *,
    session: AsyncSession,
    ingestion_fixture_dir: Path,
) -> RecallIngestionResult:
    openfda_records = OpenFDADeviceEnforcementConnector().parse_records(
        load_json(ingestion_fixture_dir / "openfda_device_enforcement.json"),
        DEMO_RETRIEVED_AT,
    )
    cpsc_records = CPSCRecallConnector().parse_records(
        load_json(ingestion_fixture_dir / "cpsc_recalls.json"),
        DEMO_RETRIEVED_AT,
    )
    return await RecallIngestionRepository(session).persist_records(
        [*openfda_records, *cpsc_records],
    )


async def seed_upload_fixture(
    *,
    session: AsyncSession,
    object_store: ObjectStore,
    settings: Settings,
    document_fixture_dir: Path,
) -> DocumentPersistenceResult:
    content = (document_fixture_dir / "sample_recall_notice.pdf").read_bytes()
    processed = DocumentProcessingService(
        object_store=object_store,
        settings=settings,
    ).process_upload(
        original_file_name="sample_recall_notice.pdf",
        content_type="application/pdf",
        content=content,
        retrieved_at=DEMO_RETRIEVED_AT,
    )
    return await DocumentProcessingRepository(session).persist_processed_upload(processed)


async def load_document_chunk_ids(
    session: AsyncSession,
    document_result: DocumentPersistenceResult,
) -> tuple[Any, ...]:
    result = await session.scalars(
        select(DocumentChunk.id)
        .where(DocumentChunk.document_asset_id == document_result.document_asset.id)
        .order_by(DocumentChunk.chunk_key)
    )
    return tuple(result.all())


async def async_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Seed deterministic local demo data.")
    parser.add_argument(
        "--memory-object-store",
        action="store_true",
        help="Use the in-memory object-store adapter instead of configured S3/MinIO.",
    )
    parser.add_argument(
        "--reset-local-demo-data",
        action="store_true",
        help=(
            "Delete local demo source systems openfda, cpsc, and upload before seeding. "
            "Use only for disposable Compose demo databases."
        ),
    )
    args = parser.parse_args(argv)

    settings = get_settings()
    object_store: ObjectStore | None = None
    if args.memory_object_store:
        from recallgraph_api.documents.storage import InMemoryObjectStore

        object_store = InMemoryObjectStore()

    session_factory = create_session_factory(settings)
    async with session_factory() as session:
        result = await seed_demo_data(
            session=session,
            object_store=object_store,
            settings=settings,
            reset_local_demo_data=args.reset_local_demo_data,
        )
        await session.commit()

    print(json.dumps(result.as_dict(), indent=2, sort_keys=True))
    return 0


def main(argv: list[str] | None = None) -> int:
    return asyncio.run(async_main(argv))


if __name__ == "__main__":
    raise SystemExit(main())
