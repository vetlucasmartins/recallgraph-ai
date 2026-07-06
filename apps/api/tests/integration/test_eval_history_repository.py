import os

import pytest

from recallgraph_api.database import create_session_factory
from recallgraph_api.evals.history import EvalHistoryRecord, EvalHistoryRepository
from recallgraph_api.settings import Settings

pytestmark = pytest.mark.integration


@pytest.mark.skipif(
    os.environ.get("RUN_DATABASE_SMOKE") != "1",
    reason="set RUN_DATABASE_SMOKE=1 and DATABASE_URL after running migrations",
)
async def test_eval_history_repository_records_metric_against_existing_schema() -> None:
    settings = Settings(_env_file=None)
    session_factory = create_session_factory(settings)

    async with session_factory() as session:
        repository = EvalHistoryRepository(session)
        created = await repository.record_metric(
            EvalHistoryRecord(
                eval_run_id="eval-step8-smoke",
                dataset_version="rag_questions.v1",
                prompt_version="deterministic-report-draft.v1",
                model_version="deterministic-local-reranker.v1",
                retriever_version="hybrid.v1",
                metric_name="citation_precision",
                metric_value=0.9,
                pass_fail=True,
                trace_url="local://trace-step8",
                record_metadata={"fixture": "step8"},
            )
        )
        await session.commit()
        recent = await repository.list_recent(limit=1)

    assert created.eval_run_id == "eval-step8-smoke"
    assert recent[0].metric_name == "citation_precision"
    assert float(recent[0].metric_value) == pytest.approx(0.9)
    assert recent[0].pass_fail is True
    assert recent[0].record_metadata == {"fixture": "step8"}
