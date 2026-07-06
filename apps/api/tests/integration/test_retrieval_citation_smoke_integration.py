import os
from pathlib import Path

import pytest

from recallgraph_api.database import create_session_factory
from recallgraph_api.demo.seed import seed_demo_data
from recallgraph_api.documents.storage import InMemoryObjectStore
from recallgraph_api.evals.retrieval_citation_smoke import run_retrieval_citation_smoke
from recallgraph_api.settings import Settings

pytestmark = pytest.mark.integration

PROJECT_ROOT = Path(__file__).resolve().parents[4]
FIXTURE_PATH = PROJECT_ROOT / "packages" / "evals" / "fixtures" / (
    "retrieval_citation_smoke.v1.jsonl"
)


@pytest.mark.skipif(
    os.environ.get("RUN_DATABASE_SMOKE") != "1",
    reason="set RUN_DATABASE_SMOKE=1 and DATABASE_URL after running migrations",
)
async def test_retrieval_citation_smoke_measures_seeded_demo_rag_path() -> None:
    settings = Settings(_env_file=None)
    session_factory = create_session_factory(settings)

    async with session_factory() as session:
        await seed_demo_data(
            session=session,
            object_store=InMemoryObjectStore(),
            settings=settings,
            reset_local_demo_data=True,
        )
        await session.commit()

        report = await run_retrieval_citation_smoke(
            session=session,
            fixture_path=FIXTURE_PATH,
        )

    assert report["seeded_chunks"]["total_chunks"] == 2
    assert report["seeded_chunks"]["total_embedded_chunks"] == 2
    assert report["rag_answer_smoke"]["case_count"] == 3
    assert report["rag_answer_smoke"]["answered_count"] == 2
    assert report["rag_answer_smoke"]["abstained_count"] == 1
    assert report["rag_answer_smoke"]["expected_status_match_count"] == 3
    assert report["rag_answer_smoke"]["citation_count"] == 2
    assert report["rag_answer_smoke"]["citation_supported_count"] == 2
    assert report["citation_verifier_smoke"]["case_count"] == 1
    assert report["citation_verifier_smoke"]["prompt_injection_rejection_count"] == 1
    assert report["citation_verifier_smoke"]["expected_result_match_count"] == 1
    assert report["operation_names"] == [
        "rag.answer",
        "retrieval.hybrid",
        "retrieval.vector_search",
        "retrieval.lexical_search",
        "retrieval.hybrid_fusion",
        "retrieval.rerank",
        "citation.audit",
    ]
