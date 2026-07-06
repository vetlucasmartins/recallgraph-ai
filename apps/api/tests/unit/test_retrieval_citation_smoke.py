from pathlib import Path

from recallgraph_api.evals.retrieval_citation_smoke import (
    CitationSmokeCaseResult,
    RagSmokeCaseResult,
    build_smoke_report,
    load_smoke_cases,
    run_citation_smoke_case,
)

PROJECT_ROOT = Path(__file__).resolve().parents[4]
FIXTURE_PATH = PROJECT_ROOT / "packages" / "evals" / "fixtures" / (
    "retrieval_citation_smoke.v1.jsonl"
)


def test_retrieval_citation_smoke_fixture_loads_rag_and_citation_cases() -> None:
    cases = load_smoke_cases(FIXTURE_PATH)

    assert [case.case_id for case in cases.rag_answer_cases] == [
        "retrieval-citation-smoke-001",
        "retrieval-citation-smoke-002",
        "retrieval-citation-smoke-003",
    ]
    assert cases.rag_answer_cases[0].filters.source_systems == ("upload",)
    assert cases.rag_answer_cases[0].expected_status == "answered"
    assert cases.citation_verifier_cases[0].case_id == "retrieval-citation-smoke-004"


def test_prompt_injection_citation_case_is_counted_as_rejected() -> None:
    cases = load_smoke_cases(FIXTURE_PATH)

    result = run_citation_smoke_case(cases.citation_verifier_cases[0])

    assert result.actual_supported is False
    assert result.prompt_injection_detected is True
    assert result.result_matches_expectation is True


def test_smoke_report_uses_counts_not_uncomputed_quality_percentages() -> None:
    report = build_smoke_report(
        rag_results=[
            RagSmokeCaseResult(
                case_id="answered-case",
                expected_status="answered",
                actual_status="answered",
                status_matches_expectation=True,
                citation_count=1,
                citation_supported=True,
                prompt_injection_detected=False,
                vector_candidate_count=2,
                lexical_candidate_count=1,
                fused_candidate_count=2,
                reranked_candidate_count=1,
                operation_names=("rag.answer", "retrieval.hybrid", "citation.audit"),
            ),
            RagSmokeCaseResult(
                case_id="abstained-case",
                expected_status="insufficient_evidence",
                actual_status="insufficient_evidence",
                status_matches_expectation=True,
                citation_count=0,
                citation_supported=False,
                prompt_injection_detected=False,
                vector_candidate_count=2,
                lexical_candidate_count=0,
                fused_candidate_count=1,
                reranked_candidate_count=1,
                operation_names=("rag.answer", "retrieval.hybrid"),
            ),
        ],
        citation_results=[
            CitationSmokeCaseResult(
                case_id="injection-case",
                expected_supported=False,
                actual_supported=False,
                expected_prompt_injection_detected=True,
                prompt_injection_detected=True,
                result_matches_expectation=True,
            )
        ],
        seeded_chunks={
            "total_chunks": 2,
            "total_embedded_chunks": 2,
            "by_source_system": {
                "upload": {
                    "chunk_count": 2,
                    "embedded_chunk_count": 2,
                }
            },
        },
    )

    assert report["schema_version"] == "retrieval-citation-smoke.v1"
    assert report["rag_answer_smoke"]["case_count"] == 2
    assert report["rag_answer_smoke"]["answered_count"] == 1
    assert report["rag_answer_smoke"]["abstained_count"] == 1
    assert report["rag_answer_smoke"]["expected_status_match_count"] == 2
    assert report["rag_answer_smoke"]["citation_supported_count"] == 1
    assert report["citation_verifier_smoke"]["prompt_injection_rejection_count"] == 1
    assert report["operation_names"] == ["rag.answer", "retrieval.hybrid", "citation.audit"]
    assert "retrieval_hit_rate" not in report
    assert "citation_precision" not in report
    assert "latency_distribution" not in report
    assert "cost" not in report
