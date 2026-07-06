from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter
from typing import Protocol
from uuid import UUID

from recallgraph_api.observability.traces import (
    LocalTraceCollector,
    TraceOperation,
    capture_optional_span,
)
from recallgraph_api.retrieval.contracts import EmbeddingAdapter, RetrievalFilters
from recallgraph_api.retrieval.embeddings import EmbeddingStatus
from recallgraph_api.retrieval.search import LexicalSearchResult, RetrievalSearchResult


@dataclass(frozen=True, slots=True)
class HybridWeights:
    vector: float = 0.65
    lexical: float = 0.35

    def __post_init__(self) -> None:
        if self.vector < 0 or self.lexical < 0:
            raise ValueError("hybrid weights must be non-negative")
        if self.vector == 0 and self.lexical == 0:
            raise ValueError("at least one hybrid weight must be positive")

    def as_trace_dict(self) -> dict[str, float]:
        return {"vector": self.vector, "lexical": self.lexical}


@dataclass(frozen=True, slots=True)
class HybridSearchResult:
    chunk_id: UUID
    source_record_id: UUID | None
    document_asset_id: UUID | None
    page_number: int | None
    text_content: str
    citation_metadata: dict[str, object]
    vector_rank: int | None
    vector_distance: float | None
    vector_score: float | None
    normalized_vector_score: float
    lexical_rank: int | None
    lexical_score: float | None
    normalized_lexical_score: float
    hybrid_score: float
    matched_by: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class HybridRetrievalTrace:
    original_query: str
    lexical_query: str
    filters: dict[str, list[str]]
    vector_candidates: list[UUID]
    lexical_candidates: list[UUID]
    fused_candidates: list[UUID]
    returned_count: int
    weights: dict[str, float]
    latency_ms: float

    def as_trace_dict(self) -> dict[str, object]:
        return {
            "original_query": self.original_query,
            "lexical_query": self.lexical_query,
            "filters": self.filters,
            "vector_candidates": [str(chunk_id) for chunk_id in self.vector_candidates],
            "lexical_candidates": [str(chunk_id) for chunk_id in self.lexical_candidates],
            "fused_candidates": [str(chunk_id) for chunk_id in self.fused_candidates],
            "returned_count": self.returned_count,
            "weights": self.weights,
            "latency_ms": self.latency_ms,
        }


@dataclass(frozen=True, slots=True)
class HybridRetrievalResponse:
    results: list[HybridSearchResult]
    trace: HybridRetrievalTrace


class HybridRetrievalRepository(Protocol):
    async def search_by_vector(
        self,
        *,
        query_embedding: tuple[float, ...],
        filters: RetrievalFilters,
        top_k: int,
    ) -> list[RetrievalSearchResult]:
        ...

    async def search_by_lexical(
        self,
        *,
        query: str,
        filters: RetrievalFilters,
        top_k: int,
    ) -> list[LexicalSearchResult]:
        ...


class HybridRetrievalService:
    def __init__(
        self,
        *,
        adapter: EmbeddingAdapter,
        repository: HybridRetrievalRepository,
        weights: HybridWeights | None = None,
    ) -> None:
        self._adapter = adapter
        self._repository = repository
        self._weights = weights or HybridWeights()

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
        if top_k <= 0:
            raise ValueError("top_k must be positive")
        if candidate_pool_size <= 0:
            raise ValueError("candidate_pool_size must be positive")

        started = perf_counter()
        active_filters = filters or RetrievalFilters()
        lexical_query = normalize_lexical_query(query)
        with capture_optional_span(
            trace_collector,
            TraceOperation.RETRIEVAL_HYBRID,
            parent_span_id=parent_span_id,
            metadata={
                "query": query,
                "filters": active_filters.as_trace_dict(),
                "top_k": top_k,
                "candidate_pool_size": candidate_pool_size,
                "weights": self._weights.as_trace_dict(),
                "embedding_model": self._adapter.model_name,
                "embedding_model_version": self._adapter.model_version,
            },
        ) as hybrid_span:
            child_parent_span_id = (
                hybrid_span.span_id if hybrid_span is not None else parent_span_id
            )
            query_embedding = self._adapter.embed(query)

            if query_embedding.status != EmbeddingStatus.SUCCESS:
                latency_ms = (perf_counter() - started) * 1000
                if hybrid_span is not None:
                    hybrid_span.set_metadata(
                        embedding_status=status_value(query_embedding.status),
                        returned_count=0,
                    )
                trace = HybridRetrievalTrace(
                    original_query=query,
                    lexical_query=lexical_query,
                    filters=active_filters.as_trace_dict(),
                    vector_candidates=[],
                    lexical_candidates=[],
                    fused_candidates=[],
                    returned_count=0,
                    weights=self._weights.as_trace_dict(),
                    latency_ms=latency_ms,
                )
                return HybridRetrievalResponse(results=[], trace=trace)

            with capture_optional_span(
                trace_collector,
                TraceOperation.RETRIEVAL_VECTOR_SEARCH,
                parent_span_id=child_parent_span_id,
                metadata={"filters": active_filters.as_trace_dict(), "top_k": candidate_pool_size},
            ) as vector_span:
                vector_results = await self._repository.search_by_vector(
                    query_embedding=query_embedding.vector,
                    filters=active_filters,
                    top_k=candidate_pool_size,
                )
                if vector_span is not None:
                    vector_span.set_metadata(
                        returned_count=len(vector_results),
                        source_chunk_ids=[result.chunk_id for result in vector_results],
                    )

            with capture_optional_span(
                trace_collector,
                TraceOperation.RETRIEVAL_LEXICAL_SEARCH,
                parent_span_id=child_parent_span_id,
                metadata={
                    "lexical_query": lexical_query,
                    "filters": active_filters.as_trace_dict(),
                    "top_k": candidate_pool_size,
                },
            ) as lexical_span:
                lexical_results = await self._repository.search_by_lexical(
                    query=lexical_query,
                    filters=active_filters,
                    top_k=candidate_pool_size,
                )
                if lexical_span is not None:
                    lexical_span.set_metadata(
                        returned_count=len(lexical_results),
                        source_chunk_ids=[result.chunk_id for result in lexical_results],
                    )

            with capture_optional_span(
                trace_collector,
                TraceOperation.RETRIEVAL_HYBRID_FUSION,
                parent_span_id=child_parent_span_id,
                metadata={
                    "vector_candidate_count": len(vector_results),
                    "lexical_candidate_count": len(lexical_results),
                    "top_k": top_k,
                    "weights": self._weights.as_trace_dict(),
                },
            ) as fusion_span:
                fused_results = fuse_hybrid_candidates(
                    vector_results=vector_results,
                    lexical_results=lexical_results,
                    top_k=top_k,
                    weights=self._weights,
                )
                if fusion_span is not None:
                    fusion_span.set_metadata(
                        returned_count=len(fused_results),
                        source_chunk_ids=[result.chunk_id for result in fused_results],
                    )

            latency_ms = (perf_counter() - started) * 1000
            if hybrid_span is not None:
                hybrid_span.set_metadata(
                    embedding_status=status_value(query_embedding.status),
                    vector_candidate_count=len(vector_results),
                    lexical_candidate_count=len(lexical_results),
                    returned_count=len(fused_results),
                    source_chunk_ids=[result.chunk_id for result in fused_results],
                )
            trace = HybridRetrievalTrace(
                original_query=query,
                lexical_query=lexical_query,
                filters=active_filters.as_trace_dict(),
                vector_candidates=[result.chunk_id for result in vector_results],
                lexical_candidates=[result.chunk_id for result in lexical_results],
                fused_candidates=[result.chunk_id for result in fused_results],
                returned_count=len(fused_results),
                weights=self._weights.as_trace_dict(),
                latency_ms=latency_ms,
            )
            return HybridRetrievalResponse(results=fused_results, trace=trace)


def fuse_hybrid_candidates(
    *,
    vector_results: list[RetrievalSearchResult],
    lexical_results: list[LexicalSearchResult],
    top_k: int,
    weights: HybridWeights,
) -> list[HybridSearchResult]:
    if top_k <= 0:
        raise ValueError("top_k must be positive")

    vector_max = max((result.score for result in vector_results), default=0.0)
    lexical_max = max((result.score for result in lexical_results), default=0.0)
    candidates: dict[UUID, dict[str, object]] = {}

    for rank, result in enumerate(vector_results, start=1):
        candidate = candidates.setdefault(result.chunk_id, {"base": result})
        candidate["base"] = result
        candidate["vector_rank"] = rank
        candidate["vector_distance"] = result.distance
        candidate["vector_score"] = result.score
        candidate["normalized_vector_score"] = normalize_score(result.score, vector_max)

    for rank, result in enumerate(lexical_results, start=1):
        candidate = candidates.setdefault(result.chunk_id, {"base": result})
        candidate["lexical_rank"] = rank
        candidate["lexical_score"] = result.score
        candidate["normalized_lexical_score"] = normalize_score(result.score, lexical_max)

    fused = [hybrid_result_from_candidate(candidate, weights) for candidate in candidates.values()]
    fused.sort(
        key=lambda result: (
            -result.hybrid_score,
            -(len(result.matched_by)),
            result.vector_rank or 10_000,
            result.lexical_rank or 10_000,
            str(result.chunk_id),
        )
    )
    return fused[:top_k]


def hybrid_result_from_candidate(
    candidate: dict[str, object],
    weights: HybridWeights,
) -> HybridSearchResult:
    base = candidate["base"]
    vector_rank = candidate.get("vector_rank")
    lexical_rank = candidate.get("lexical_rank")
    normalized_vector_score = float(candidate.get("normalized_vector_score", 0.0))
    normalized_lexical_score = float(candidate.get("normalized_lexical_score", 0.0))
    matched_by: list[str] = []

    if vector_rank is not None:
        matched_by.append("vector")
    if lexical_rank is not None:
        matched_by.append("lexical")

    return HybridSearchResult(
        chunk_id=base.chunk_id,
        source_record_id=base.source_record_id,
        document_asset_id=base.document_asset_id,
        page_number=base.page_number,
        text_content=base.text_content,
        citation_metadata=base.citation_metadata,
        vector_rank=vector_rank if isinstance(vector_rank, int) else None,
        vector_distance=optional_float(candidate.get("vector_distance")),
        vector_score=optional_float(candidate.get("vector_score")),
        normalized_vector_score=normalized_vector_score,
        lexical_rank=lexical_rank if isinstance(lexical_rank, int) else None,
        lexical_score=optional_float(candidate.get("lexical_score")),
        normalized_lexical_score=normalized_lexical_score,
        hybrid_score=round(
            (weights.vector * normalized_vector_score)
            + (weights.lexical * normalized_lexical_score),
            6,
        ),
        matched_by=tuple(matched_by),
    )


def normalize_score(score: float, max_score: float) -> float:
    if max_score <= 0:
        return 0.0
    return round(max(0.0, score) / max_score, 6)


def normalize_lexical_query(query: str) -> str:
    return " ".join(query.split())


def optional_float(value: object) -> float | None:
    if value is None:
        return None
    return float(value)


def status_value(status: object) -> str:
    return str(getattr(status, "value", status))
