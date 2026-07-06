import os
from uuid import uuid4

import pytest

from recallgraph_api.agents.persistence import AgentRunRepository
from recallgraph_api.database import create_session_factory
from recallgraph_api.settings import Settings

pytestmark = pytest.mark.integration


@pytest.mark.skipif(
    os.environ.get("RUN_DATABASE_SMOKE") != "1",
    reason="set RUN_DATABASE_SMOKE=1 and DATABASE_URL after running migrations",
)
async def test_agent_run_repository_persists_workflow_boundary() -> None:
    settings = Settings(_env_file=None)
    session_factory = create_session_factory(settings)
    run_id = uuid4()

    async with session_factory() as session:
        repository = AgentRunRepository(session)
        created = await repository.create_started(
            run_id=run_id,
            workflow_name="risk_investigation.v1",
            status="running",
            input_payload={
                "question": "What changed for the battery product?",
                "prompt_versions": {"planning": "deterministic-planning.v1"},
                "model_versions": {"risk_scoring": "deterministic-risk-placeholder.v1"},
                "tool_metadata": {"retrieval_tool": "bounded_rag_answer_service"},
            },
            trace_id="trace-test",
        )
        completed = await repository.complete(
            run_id=created.id,
            status="completed",
            output_payload={
                "status": "completed",
                "citations": [{"chunk_id": str(uuid4())}],
                "citation_audit": {"status": "passed"},
            },
        )
        await session.commit()
        fetched = await repository.get(run_id)

    assert fetched is not None
    assert completed.id == run_id
    assert fetched.workflow_name == "risk_investigation.v1"
    assert fetched.status == "completed"
    assert fetched.input_payload["question"] == "What changed for the battery product?"
    assert fetched.output_payload["citation_audit"] == {"status": "passed"}
    assert fetched.trace_id == "trace-test"
    assert fetched.completed_at is not None
