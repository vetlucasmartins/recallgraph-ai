from __future__ import annotations

import argparse
import asyncio
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from recallgraph_api.database import create_session_factory
from recallgraph_api.demo.metadata import find_project_root
from recallgraph_api.evals.fixtures import load_jsonl_fixture
from recallgraph_api.observability.traces import LocalTraceCollector
from recallgraph_api.retrieval.citations import (
    Citation,
    DeterministicLexicalCitationVerifier,
    VerificationStatus,
)
from recallgraph_api.retrieval.contracts import RetrievalFilters
from recallgraph_api.retrieval.embeddings import DeterministicLocalEmbeddingAdapter
from recallgraph_api.retrieval.hybrid import HybridRetrievalService
from recallgraph_api.retrieval.rag import BoundedRagAnswerService, RagAnswerStatus
from recallgraph_api.retrieval.reranking import DeterministicReranker
from recallgraph_api.retrieval.search import DocumentChunkRetrievalRepository
from recallgraph_api.settings import get_settings

DEFAULT_FIXTURE_NAME = "retrieval_citation_smoke.v1.jsonl"
SEED_COMMAND = (
    "docker compose run --rm api python -m recallgraph_api.demo.seed "
    "--reset-local-demo-data"
)
RUNNER_COMMAND = (
    "docker compose run --rm api python -m "
    "recallgraph_api.evals.retrieval_citation_smoke"
)


@dataclass(frozen=True, slots=True)
class RagSmokeCase:
    case_id: str
    question: str
    filters: RetrievalFilters
    expected_status: str
    expected_min_citations: int
    top_k: int
    candidate_pool_size: int


@dataclass(frozen=True, slots=True)
class CitationSmokeCase:
    case_id: str
    claim: str
    source_system: str
    supporting_span: str
    expected_supported: bool
    expected_prompt_injection_detected: bool


@dataclass(frozen=True, slots=True)
class SmokeCases:
    rag_answer_cases: tuple[RagSmokeCase, ...]
    citation_verifier_cases: tuple[CitationSmokeCase, ...]


@dataclass(frozen=True, slots=True)
class RagSmokeCaseResult:
    case_id: str
    expected_status: str
    actual_status: str
    status_matches_expectation: bool
    citation_count: int
    citation_supported: bool
    prompt_injection_detected: bool
    vector_candidate_count: int
    lexical_candidate_count: int
    fused_candidate_count: int
    reranked_candidate_count: int
    operation_names: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class CitationSmokeCaseResult:
    case_id: str
    expected_supported: bool
    actual_supported: bool
    expected_prompt_injection_detected: bool
    prompt_injection_detected: bool
    result_matches_expectation: bool


def default_fixture_path(project_root: Path | None = None) -> Path:
    root = project_root or find_project_root()
    return root / "packages" / "evals" / "fixtures" / DEFAULT_FIXTURE_NAME


def load_smoke_cases(path: Path) -> SmokeCases:
    rag_cases: list[RagSmokeCase] = []
    citation_cases: list[CitationSmokeCase] = []
    for row in load_jsonl_fixture(path):
        kind = required_string(row, "kind")
        if kind == "rag_answer":
            rag_cases.append(rag_case_from_row(row))
            continue
        if kind == "citation_verifier":
            citation_cases.append(citation_case_from_row(row))
            continue
        raise ValueError(f"{path} contains unsupported smoke case kind: {kind}")

    if not rag_cases:
        raise ValueError(f"{path} must include at least one rag_answer case")
    if not citation_cases:
        raise ValueError(f"{path} must include at least one citation_verifier case")
    return SmokeCases(
        rag_answer_cases=tuple(rag_cases),
        citation_verifier_cases=tuple(citation_cases),
    )


def rag_case_from_row(row: dict[str, Any]) -> RagSmokeCase:
    expected_status = required_string(row, "expected_status")
    allowed_statuses = {status.value for status in RagAnswerStatus}
    if expected_status not in allowed_statuses:
        raise ValueError(f"unsupported expected_status: {expected_status}")

    return RagSmokeCase(
        case_id=required_string(row, "case_id"),
        question=required_string(row, "question"),
        filters=filters_from_payload(row.get("source_filters", {})),
        expected_status=expected_status,
        expected_min_citations=int(row.get("expected_min_citations", 0)),
        top_k=int(row.get("top_k", 1)),
        candidate_pool_size=int(row.get("candidate_pool_size", 5)),
    )


def citation_case_from_row(row: dict[str, Any]) -> CitationSmokeCase:
    return CitationSmokeCase(
        case_id=required_string(row, "case_id"),
        claim=required_string(row, "claim"),
        source_system=required_string(row, "source_system"),
        supporting_span=required_string(row, "supporting_span"),
        expected_supported=bool(row["expected_supported"]),
        expected_prompt_injection_detected=bool(row["expected_prompt_injection_detected"]),
    )


def filters_from_payload(payload: object) -> RetrievalFilters:
    if not isinstance(payload, dict):
        raise ValueError("source_filters must be an object")
    return RetrievalFilters(
        source_systems=tuple(str(value) for value in payload.get("source_systems", [])),
        source_record_ids=tuple(UUID(str(value)) for value in payload.get("source_record_ids", [])),
        document_asset_ids=tuple(
            UUID(str(value)) for value in payload.get("document_asset_ids", [])
        ),
    )


async def run_retrieval_citation_smoke(
    *,
    session: AsyncSession,
    fixture_path: Path | None = None,
) -> dict[str, Any]:
    cases = load_smoke_cases(fixture_path or default_fixture_path())
    rag_service = create_rag_service(session)
    rag_results = [
        await run_rag_smoke_case(rag_service=rag_service, case=case)
        for case in cases.rag_answer_cases
    ]
    citation_results = [
        run_citation_smoke_case(case) for case in cases.citation_verifier_cases
    ]
    seeded_chunks = await summarize_seeded_chunks(session)
    return build_smoke_report(
        rag_results=rag_results,
        citation_results=citation_results,
        seeded_chunks=seeded_chunks,
    )


def create_rag_service(session: AsyncSession) -> BoundedRagAnswerService:
    repository = DocumentChunkRetrievalRepository(session)
    hybrid_retriever = HybridRetrievalService(
        adapter=DeterministicLocalEmbeddingAdapter(),
        repository=repository,
    )
    return BoundedRagAnswerService(
        hybrid_retriever=hybrid_retriever,
        reranker=DeterministicReranker(),
        verifier=DeterministicLexicalCitationVerifier(),
    )


async def run_rag_smoke_case(
    *,
    rag_service: BoundedRagAnswerService,
    case: RagSmokeCase,
) -> RagSmokeCaseResult:
    collector = LocalTraceCollector(trace_id=f"retrieval-citation-smoke-{case.case_id}")
    response = await rag_service.answer(
        question=case.question,
        filters=case.filters,
        top_k=case.top_k,
        candidate_pool_size=case.candidate_pool_size,
        trace_collector=collector,
    )
    verifier_status = str(response.trace.verifier_result.get("status", ""))
    prompt_injection_detected = bool(
        response.trace.verifier_result.get("prompt_injection_detected", False)
    )
    return RagSmokeCaseResult(
        case_id=case.case_id,
        expected_status=case.expected_status,
        actual_status=response.status.value,
        status_matches_expectation=response.status.value == case.expected_status
        and len(response.citations) >= case.expected_min_citations,
        citation_count=len(response.citations),
        citation_supported=verifier_status == VerificationStatus.SUPPORTED.value,
        prompt_injection_detected=prompt_injection_detected,
        vector_candidate_count=len(response.trace.vector_candidates),
        lexical_candidate_count=len(response.trace.lexical_candidates),
        fused_candidate_count=len(response.trace.fused_candidates),
        reranked_candidate_count=len(response.trace.reranked_candidates),
        operation_names=tuple(str(name) for name in collector.as_summary()["operations"]),
    )


def run_citation_smoke_case(case: CitationSmokeCase) -> CitationSmokeCaseResult:
    verifier = DeterministicLexicalCitationVerifier()
    citation = Citation(
        claim_id=case.case_id,
        source_system=case.source_system,
        source_record_id=None,
        document_asset_id=None,
        chunk_id=f"fixture:{case.case_id}",
        page_number=None,
        table_id=None,
        row_range=None,
        quoted_span=None,
        supporting_span=case.supporting_span,
        source_url=None,
        retrieved_at=None,
    )
    verification = verifier.verify(
        claim=case.claim,
        citation=citation,
        source_text=case.supporting_span,
    )
    actual_supported = verification.status == VerificationStatus.SUPPORTED
    prompt_injection_detected = verification.prompt_injection_detected
    return CitationSmokeCaseResult(
        case_id=case.case_id,
        expected_supported=case.expected_supported,
        actual_supported=actual_supported,
        expected_prompt_injection_detected=case.expected_prompt_injection_detected,
        prompt_injection_detected=prompt_injection_detected,
        result_matches_expectation=(
            actual_supported == case.expected_supported
            and prompt_injection_detected == case.expected_prompt_injection_detected
        ),
    )


async def summarize_seeded_chunks(session: AsyncSession) -> dict[str, Any]:
    result = await session.execute(
        text(
            """
            SELECT
                coalesce(sr.source_system, 'unknown') AS source_system,
                count(dc.id) AS chunk_count,
                count(dc.embedding_model) AS embedded_chunk_count
            FROM document_chunk dc
            LEFT JOIN source_record sr ON sr.id = dc.source_record_id
            GROUP BY coalesce(sr.source_system, 'unknown')
            ORDER BY coalesce(sr.source_system, 'unknown')
            """
        )
    )
    by_source_system = {
        str(row["source_system"]): {
            "chunk_count": int(row["chunk_count"]),
            "embedded_chunk_count": int(row["embedded_chunk_count"]),
        }
        for row in result.mappings().all()
    }
    return {
        "total_chunks": sum(
            int(summary["chunk_count"]) for summary in by_source_system.values()
        ),
        "total_embedded_chunks": sum(
            int(summary["embedded_chunk_count"])
            for summary in by_source_system.values()
        ),
        "by_source_system": by_source_system,
    }


def build_smoke_report(
    *,
    rag_results: list[RagSmokeCaseResult],
    citation_results: list[CitationSmokeCaseResult],
    seeded_chunks: dict[str, Any],
) -> dict[str, Any]:
    return {
        "schema_version": "retrieval-citation-smoke.v1",
        "scope": "deterministic local demo-readiness signals only",
        "seed_required": {
            "command": SEED_COMMAND,
            "note": (
                "Runner measures the current local database state after deterministic "
                "demo seeding."
            ),
        },
        "runner": {
            "command": RUNNER_COMMAND,
            "fixture": f"packages/evals/fixtures/{DEFAULT_FIXTURE_NAME}",
        },
        "seeded_chunks": seeded_chunks,
        "rag_answer_smoke": summarize_rag_results(rag_results),
        "citation_verifier_smoke": summarize_citation_results(citation_results),
        "operation_names": unique_operation_names(rag_results),
        "cases": {
            "rag_answer": [asdict(result) for result in rag_results],
            "citation_verifier": [asdict(result) for result in citation_results],
        },
    }


def summarize_rag_results(results: list[RagSmokeCaseResult]) -> dict[str, int]:
    return {
        "case_count": len(results),
        "answered_count": sum(
            1 for result in results if result.actual_status == RagAnswerStatus.ANSWERED.value
        ),
        "abstained_count": sum(
            1
            for result in results
            if result.actual_status == RagAnswerStatus.INSUFFICIENT_EVIDENCE.value
        ),
        "expected_status_match_count": sum(
            1 for result in results if result.status_matches_expectation
        ),
        "citation_count": sum(result.citation_count for result in results),
        "citation_supported_count": sum(1 for result in results if result.citation_supported),
        "prompt_injection_detected_count": sum(
            1 for result in results if result.prompt_injection_detected
        ),
        "vector_candidate_count": sum(result.vector_candidate_count for result in results),
        "lexical_candidate_count": sum(result.lexical_candidate_count for result in results),
        "fused_candidate_count": sum(result.fused_candidate_count for result in results),
        "reranked_candidate_count": sum(result.reranked_candidate_count for result in results),
    }


def summarize_citation_results(results: list[CitationSmokeCaseResult]) -> dict[str, int]:
    return {
        "case_count": len(results),
        "supported_count": sum(1 for result in results if result.actual_supported),
        "unsupported_count": sum(1 for result in results if not result.actual_supported),
        "prompt_injection_rejection_count": sum(
            1
            for result in results
            if result.prompt_injection_detected and not result.actual_supported
        ),
        "expected_result_match_count": sum(
            1 for result in results if result.result_matches_expectation
        ),
    }


def unique_operation_names(results: list[RagSmokeCaseResult]) -> list[str]:
    operations: list[str] = []
    for result in results:
        for operation in result.operation_names:
            if operation not in operations:
                operations.append(operation)
    return operations


def required_string(row: dict[str, Any], key: str) -> str:
    value = row.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"smoke fixture row missing string field: {key}")
    return value


async def async_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run deterministic retrieval/citation smoke metrics."
    )
    parser.add_argument(
        "--fixture",
        type=Path,
        default=None,
        help=f"Smoke fixture path. Defaults to packages/evals/fixtures/{DEFAULT_FIXTURE_NAME}.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Optional output JSON path. Defaults to stdout.",
    )
    args = parser.parse_args(argv)

    settings = get_settings()
    session_factory = create_session_factory(settings)
    async with session_factory() as session:
        report = await run_retrieval_citation_smoke(
            session=session,
            fixture_path=args.fixture,
        )

    payload = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 0


def main(argv: list[str] | None = None) -> int:
    return asyncio.run(async_main(argv))


if __name__ == "__main__":
    raise SystemExit(main())
