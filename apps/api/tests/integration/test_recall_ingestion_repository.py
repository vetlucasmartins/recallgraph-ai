import json
import os
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import func, select

from recallgraph_api.database import create_session_factory
from recallgraph_api.ingestion.openfda import OpenFDADeviceEnforcementConnector
from recallgraph_api.ingestion.persistence import RecallIngestionRepository
from recallgraph_api.models import Company, Product, RecallEvent, SourceRecord
from recallgraph_api.settings import Settings

pytestmark = pytest.mark.integration

FIXTURE_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "ingestion"
RETRIEVED_AT = datetime(2026, 7, 2, 12, 0, tzinfo=UTC)


def load_fixture(name: str) -> dict:
    return json.loads((FIXTURE_DIR / name).read_text())


@pytest.mark.skipif(
    os.environ.get("RUN_DATABASE_SMOKE") != "1",
    reason="set RUN_DATABASE_SMOKE=1 and DATABASE_URL after running migrations",
)
async def test_recall_ingestion_persistence_is_idempotent() -> None:
    settings = Settings(_env_file=None)
    session_factory = create_session_factory(settings)
    records = OpenFDADeviceEnforcementConnector().parse_records(
        load_fixture("openfda_device_enforcement.json"),
        RETRIEVED_AT,
    )

    async with session_factory() as session:
        repository = RecallIngestionRepository(session)
        first_result = await repository.persist_records(records)
        await session.commit()

        second_result = await repository.persist_records(records)
        await session.commit()

        source_count = await session.scalar(
            select(func.count())
            .select_from(SourceRecord)
            .where(SourceRecord.source_record_id.in_(["device:94567", "device:94568"]))
        )
        company_count = await session.scalar(
            select(func.count())
            .select_from(Company)
            .where(
                Company.external_id.in_(
                    [
                        "openfda:acme-medical-devices-llc",
                        "openfda:northstar-diagnostics-inc",
                    ]
                )
            )
        )
        product_count = await session.scalar(
            select(func.count())
            .select_from(Product)
            .where(Product.name.in_([
                "Acme infusion pump model IP-100",
                "Northstar glucose test strip control solution",
            ]))
        )
        recall_count = await session.scalar(
            select(func.count())
            .select_from(RecallEvent)
            .where(RecallEvent.event_key.in_(["device:94567", "device:94568"]))
        )

    assert first_result.records_seen == 2
    assert second_result.records_seen == 2
    assert source_count == 2
    assert company_count == 2
    assert product_count == 2
    assert recall_count == 2
