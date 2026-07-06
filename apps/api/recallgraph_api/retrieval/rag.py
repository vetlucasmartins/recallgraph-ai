from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum
from time import perf_counter
from typing import Protocol
from uuid import UUID

from recallgraph_api.observability.traces import (
    LocalTraceCollector,
    TraceOperation,
    capture_optional_span,
)
from recallgraph_api.retrieval.citations import (
    Citation,
    CitationVerificationResult,
    DeterministicLexicalCitationVerifier,
    VerificationStatus,
    citation_from_candidate,
)
from recallgraph_api.retrieval.contracts import RetrievalFilters
from recallgraph_api.retrieval.hybrid import HybridRetrievalResponse
from recallgraph_api.retrieval.reranking import (
    DeterministicReranker,
    RerankedResult,
    meaningful_tokens,
)

SENTENCE_PATTERN = re.compile(r"(?<=[.!?])\s+")


class RagAnswerStatus(StrEnum):
    ANSWERED = "answered"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"


@dataclass(frozen=True, slots=True)
class RagAnswerTrace:
    original_query: str
    lexical_query: str
    filters: dict[str, list[str]]
    vector_candidates: list[UUID]
    lexical_candidates: list[UUID]
    fused_candidates: list[UUID]
    reranked_candidates: list[UUID]
    citations: list[dict[str, object]]
    verifier_result: dict[str, object]
    latency_ms: float

    def as_trace_dict(self) -> dict[str, object]:
        return {
            "original_query": self.original_query,
            "lexical_query": self.lexical_query,
            "filters": self.filters,
            "vector_candidates": [str(chunk_id) for chunk_id in self.vector_candidates],
            "lexical_candidates": [str(chunk_id) for chunk_id in self.lexical_candidates],
            "fused_candidates": [str(chunk_id) for chunk_id in self.fused_candidates],
            "reranked_candidates": [str(chunk_id) for chunk_id in self.reranked_candidates],
            "citations": self.citations,
            "verifier_result": self.verifier_result,
            "latency_ms": self.latency_ms,
        }


@dataclass(frozen=True, slots=True)
class RagAnswerResponse:
    status: RagAnswerStatus
    answer: str
    citations: list[Citation]
    trace: RagAnswerTrace

    def as_dict(self) -> dict[str, object]:
        return {
            "status": self.status.value,
            "answer": self.answer,
            "citations": [citation.as_trace_dict() for citation in self.citations],
            "trace": self.trace.as_trace_dict(),
        }


class HybridRetriever(Protocol):
    async def search(
        self,
        *,
        query: str,
        filters: RetrievalFilters | None = None,
        top_k: int = 5,
        candidate_pool_size: int = 20,
        trace_collector: LocalTraceCollector | None = None,
        parent_span_id: str | None = None,
    ) -> HybridRetrievalResponse:
        ...


class BoundedRagAnswerService:
    def __init__(
        self,
        *,
        hybrid_retriever: HybridRetriever,
        reranker: DeterministicReranker,
        verifier: DeterministicLexicalCitationVerifier,
    ) -> None:
        self._hybrid_retriever = hybrid_retriever
        self._reranker = reranker
        self._verifier = verifier

    async def answer(
        self,
        *,
        question: str,
        filters: RetrievalFilters | None = None,
        top_k: int = 3,
        candidate_pool_size: int = 20,
        trace_collector: LocalTraceCollector | None = None,
        parent_span_id: str | None = None,
    ) -> RagAnswerResponse:
        if top_k <= 0:
            raise ValueError("top_k must be positive")
        if candidate_pool_size <= 0:
            raise ValueError("candidate_pool_size must be positive")

        started = perf_counter()
        active_filters = filters or RetrievalFilters()
        with capture_optional_span(
            trace_collector,
            TraceOperation.RAG_ANSWER,
            parent_span_id=parent_span_id,
            metadata={
                "question": question,
                "filters": active_filters.as_trace_dict(),
                "top_k": top_k,
                "candidate_pool_size": candidate_pool_size,
            },
        ) as rag_span:
            child_parent_span_id = rag_span.span_id if rag_span is not None else parent_span_id
            hybrid_response = await self._hybrid_retriever.search(
                query=question,
                filters=active_filters,
                top_k=top_k,
                candidate_pool_size=candidate_pool_size,
                trace_collector=trace_collector,
                parent_span_id=child_parent_span_id,
            )
            with capture_optional_span(
                trace_collector,
                TraceOperation.RETRIEVAL_RERANK,
                parent_span_id=child_parent_span_id,
                metadata={
                    "candidate_count": len(hybrid_response.results),
                    "top_k": top_k,
                    "model_name": self._reranker.model_name,
                    "model_version": self._reranker.model_version,
                },
            ) as rerank_span:
                reranked = self._reranker.rerank(
                    query=question,
                    candidates=hybrid_response.results,
                    top_k=top_k,
                )
                if rerank_span is not None:
                    rerank_span.set_metadata(
                        returned_count=len(reranked),
                        source_chunk_ids=[result.chunk_id for result in reranked],
                    )

            last_verifier_result = unsupported_verifier_result(
                claim_id="claim_001",
                explanation="no retrieved span shared terms with query",
                verifier=self._verifier,
            )
            for reranked_result in reranked:
                supporting_span = select_supporting_span(question, reranked_result.text_content)
                if supporting_span is None:
                    continue

                citation = citation_from_candidate(
                    claim_id="claim_001",
                    candidate=reranked_result.candidate,
                    supporting_span=supporting_span,
                )
                with capture_optional_span(
                    trace_collector,
                    TraceOperation.CITATION_AUDIT,
                    parent_span_id=child_parent_span_id,
                    metadata={
                        "claim_id": citation.claim_id,
                        "chunk_id": citation.chunk_id,
                        "source_system": citation.source_system,
                        "verifier_model": self._verifier.model_name,
                        "verifier_model_version": self._verifier.model_version,
                    },
                ) as citation_span:
                    verifier_result = self._verifier.verify(
                        claim=supporting_span,
                        citation=citation,
                        source_text=reranked_result.text_content,
                    )
                    if citation_span is not None:
                        citation_span.set_metadata(
                            verification_status=verifier_result.status.value,
                            prompt_injection_detected=verifier_result.prompt_injection_detected,
                            overlap_terms=verifier_result.overlap_terms,
                            missing_term_count=len(verifier_result.missing_terms),
                        )
                last_verifier_result = verifier_result
                if verifier_result.status == VerificationStatus.SUPPORTED:
                    latency_ms = (perf_counter() - started) * 1000
                    if rag_span is not None:
                        rag_span.set_metadata(
                            rag_status=RagAnswerStatus.ANSWERED.value,
                            citation_count=1,
                            returned_count=1,
                            verifier_status=verifier_result.status.value,
                        )
                    trace = build_trace(
                        question=question,
                        filters=active_filters,
                        hybrid_response=hybrid_response,
                        reranked=reranked,
                        citations=[citation],
                        verifier_result=verifier_result,
                        latency_ms=latency_ms,
                    )
                    return RagAnswerResponse(
                        status=RagAnswerStatus.ANSWERED,
                        answer=f"Based on cited evidence: {supporting_span}",
                        citations=[citation],
                        trace=trace,
                    )

            latency_ms = (perf_counter() - started) * 1000
            if rag_span is not None:
                rag_span.set_metadata(
                    rag_status=RagAnswerStatus.INSUFFICIENT_EVIDENCE.value,
                    citation_count=0,
                    returned_count=0,
                    verifier_status=last_verifier_result.status.value,
                )
            trace = build_trace(
                question=question,
                filters=active_filters,
                hybrid_response=hybrid_response,
                reranked=reranked,
                citations=[],
                verifier_result=last_verifier_result,
                latency_ms=latency_ms,
            )
            return RagAnswerResponse(
                status=RagAnswerStatus.INSUFFICIENT_EVIDENCE,
                answer="Insufficient evidence to answer from the retrieved sources.",
                citations=[],
                trace=trace,
            )


def select_supporting_span(query: str, source_text: str, *, max_chars: int = 240) -> str | None:
    query_terms = meaningful_tokens(query)
    if not query_terms:
        return None

    sentences = [
        sentence.strip()
        for sentence in SENTENCE_PATTERN.split(source_text)
        if sentence.strip()
    ]
    if not sentences:
        sentences = [source_text.strip()]

    ranked_sentences = sorted(
        sentences,
        key=lambda sentence: (
            -len(query_terms & meaningful_tokens(sentence)),
            len(sentence),
        ),
    )
    best_sentence = ranked_sentences[0]
    if not query_terms & meaningful_tokens(best_sentence):
        return None

    if len(best_sentence) <= max_chars:
        return best_sentence
    return best_sentence[: max_chars - 1].rstrip() + "."


def build_trace(
    *,
    question: str,
    filters: RetrievalFilters,
    hybrid_response: HybridRetrievalResponse,
    reranked: list[RerankedResult],
    citations: list[Citation],
    verifier_result: CitationVerificationResult,
    latency_ms: float,
) -> RagAnswerTrace:
    hybrid_trace = hybrid_response.trace
    return RagAnswerTrace(
        original_query=getattr(hybrid_trace, "original_query", question),
        lexical_query=getattr(hybrid_trace, "lexical_query", question),
        filters=getattr(hybrid_trace, "filters", filters.as_trace_dict()),
        vector_candidates=list(getattr(hybrid_trace, "vector_candidates", [])),
        lexical_candidates=list(getattr(hybrid_trace, "lexical_candidates", [])),
        fused_candidates=list(getattr(hybrid_trace, "fused_candidates", [])),
        reranked_candidates=[result.chunk_id for result in reranked],
        citations=[citation.as_trace_dict() for citation in citations],
        verifier_result=verifier_result.as_trace_dict(),
        latency_ms=latency_ms,
    )


def unsupported_verifier_result(
    *,
    claim_id: str,
    explanation: str,
    verifier: DeterministicLexicalCitationVerifier,
) -> CitationVerificationResult:
    return CitationVerificationResult(
        claim_id=claim_id,
        status=VerificationStatus.UNSUPPORTED,
        explanation=explanation,
        overlap_terms=(),
        missing_terms=(),
        prompt_injection_detected=False,
        verifier_model=verifier.model_name,
        verifier_model_version=verifier.model_version,
    )
