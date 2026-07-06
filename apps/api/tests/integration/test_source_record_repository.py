import os
from uuid import uuid4

import pytest

from recallgraph_api.database import create_session_factory
from recallgraph_api.repositories import SourceRecordCreate, SourceRecordRepository
from recallgraph_api.settings import Settings

pytestmark = pytest.mark.integration


@pytest.mark.skipif(
    os.environ.get("RUN_DATABASE_SMOKE") != "1",
    reason="set RUN_DATABASE_SMOKE=1 and DATABASE_URL after running migrations",
)
async def test_source_record_write_and_read_smoke() -> None:
    settings = Settings(_env_file=None)
    session_factory = create_session_factory(settings)

    async with session_factory() as session:
        repository = SourceRecordRepository(session)
        source_record = await repository.create(
            SourceRecordCreate(
                source_system="smoke",
                source_record_id=f"smoke-{uuid4()}",
                source_url="https://example.invalid/recall",
                raw_object_uri="s3://recallgraph-raw/smoke/payload.json",
                content_hash=uuid4().hex,
                license_or_terms_note="local smoke data",
                record_metadata={"fixture": True},
            )
        )
        await session.commit()

        fetched = await repository.get(source_record.id)

    assert fetched is not None
    assert fetched.source_system == "smoke"
    assert fetched.record_metadata == {"fixture": True}
