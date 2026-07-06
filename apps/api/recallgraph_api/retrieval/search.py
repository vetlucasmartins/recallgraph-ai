from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter
from typing import Protocol
from uuid import UUID

from sqlalchemy import bindparam, text
from sqlalchemy.ext.asyncio import AsyncSession

from recallgraph_api.observability.traces import (
    LocalTraceCollector,
    TraceOperation,
    capture_optional_span,
)
from recallgraph_api.retrieval.contracts import EmbeddingAdapter, RetrievalFilters
from recallgraph_api.retrieval.embeddings import EmbeddingStatus
from recallgraph_api.retrieval.persistence import vector_to_pgvector_literal


@dataclass(frozen=True, slots=True)
class RetrievalSearchResult:
    chunk_id: UUID
    source_record_id: UUID | None
    document_asset_id: UUID | None
    page_number: int | None
    distance: float
    score: float
    text_content: str
    citation_metadata: dict[str, object]


@dataclass(frozen=True, slots=True)
class LexicalSearchResult:
    chunk_id: UUID
    source_record_id: UUID | None
    document_asset_id: UUID | None
    page_number: int | None
    score: float
    text_content: str
    citation_metadata: dict[str, object]


@dataclass(frozen=True, slots=True)
class RetrievalTrace:
    query: str
    filters: dict[str, list[str]]
    embedding_model: str
    embedding_model_version: str
    candidate_count: int
    returned_count: int
    latency_ms: float
    source_chunk_ids: list[UUID]


@dataclass(frozen=True, slots=True)
class RetrievalResponse:
    results: list[RetrievalSearchResult]
    trace: RetrievalTrace


@dataclass(frozen=True, slots=True)
class FullTextSearchBoundary:
    persisted_tsvector_ready: bool = False
    expression_index_ready: bool = True
    search_columns: tuple[str, ...] = ("document_chunk.text_content",)
    repository_method: str = "DocumentChunkRetrievalRepository.search_by_lexical"
    next_schema_step: str = (
        "Add persisted generated tsvector columns if query volume requires lower-latency "
        "lexical retrieval."
    )


class VectorRetrievalRepository(Protocol):
    async def count_vector_candidates(self, filters: RetrievalFilters) -> int:
        ...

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


class DocumentChunkRetrievalService:
    def __init__(
        self,
        *,
        adapter: EmbeddingAdapter,
        repository: VectorRetrievalRepository,
    ) -> None:
        self._adapter = adapter
        self._repository = repository

    async def search(
        self,
        *,
        query: str,
        filters: RetrievalFilters | None = None,
        top_k: int = 10,
        trace_collector: LocalTraceCollector | None = None,
        parent_span_id: str | None = None,
    ) -> RetrievalResponse:
        if top_k <= 0:
            raise ValueError("top_k must be positive")

        active_filters = filters or RetrievalFilters()
        started = perf_counter()
        with capture_optional_span(
            trace_collector,
            TraceOperation.RETRIEVAL_SEARCH,
            parent_span_id=parent_span_id,
            metadata={
                "query": query,
                "filters": active_filters.as_trace_dict(),
                "top_k": top_k,
                "embedding_model": self._adapter.model_name,
                "embedding_model_version": self._adapter.model_version,
            },
        ) as span:
            query_embedding = self._adapter.embed(query)

            if query_embedding.status != EmbeddingStatus.SUCCESS:
                latency_ms = (perf_counter() - started) * 1000
                if span is not None:
                    span.set_metadata(
                        embedding_status=status_value(query_embedding.status),
                        returned_count=0,
                    )
                return RetrievalResponse(
                    results=[],
                    trace=RetrievalTrace(
                        query=query,
                        filters=active_filters.as_trace_dict(),
                        embedding_model=self._adapter.model_name,
                        embedding_model_version=self._adapter.model_version,
                        candidate_count=0,
                        returned_count=0,
                        latency_ms=latency_ms,
                        source_chunk_ids=[],
                    ),
                )

            candidate_count = await self._repository.count_vector_candidates(active_filters)
            results = await self._repository.search_by_vector(
                query_embedding=query_embedding.vector,
                filters=active_filters,
                top_k=top_k,
            )
            latency_ms = (perf_counter() - started) * 1000
            if span is not None:
                span.set_metadata(
                    embedding_status=status_value(query_embedding.status),
                    candidate_count=candidate_count,
                    returned_count=len(results),
                    source_chunk_ids=[result.chunk_id for result in results],
                )
            return RetrievalResponse(
                results=results,
                trace=RetrievalTrace(
                    query=query,
                    filters=active_filters.as_trace_dict(),
                    embedding_model=query_embedding.model_name,
                    embedding_model_version=query_embedding.model_version,
                    candidate_count=candidate_count,
                    returned_count=len(results),
                    latency_ms=latency_ms,
                    source_chunk_ids=[result.chunk_id for result in results],
                ),
            )


class DocumentChunkRetrievalRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def count_vector_candidates(self, filters: RetrievalFilters) -> int:
        sql = """
            SELECT count(*)
            FROM document_chunk dc
            LEFT JOIN source_record sr ON sr.id = dc.source_record_id
            WHERE dc.embedding IS NOT NULL
        """
        statement, parameters = bind_filter_conditions(sql, filters)
        return int(await self._session.scalar(statement, parameters) or 0)

    async def search_by_vector(
        self,
        *,
        query_embedding: tuple[float, ...],
        filters: RetrievalFilters,
        top_k: int,
    ) -> list[RetrievalSearchResult]:
        if top_k <= 0:
            raise ValueError("top_k must be positive")

        sql = """
            SELECT
                dc.id AS chunk_id,
                dc.source_record_id AS source_record_id,
                dc.document_asset_id AS document_asset_id,
                dc.page_number AS page_number,
                dc.table_id AS table_id,
                dc.row_range AS row_range,
                dc.chunk_key AS chunk_key,
                dc.text_content AS text_content,
                dc.metadata AS chunk_metadata,
                sr.source_system AS source_system,
                sr.source_record_id AS source_native_record_id,
                sr.source_url AS source_url,
                sr.retrieved_at AS source_retrieved_at,
                da.storage_uri AS document_storage_uri,
                da.file_name AS document_file_name,
                dc.embedding <=> CAST(:query_embedding AS vector) AS distance
            FROM document_chunk dc
            LEFT JOIN source_record sr ON sr.id = dc.source_record_id
            LEFT JOIN document_asset da ON da.id = dc.document_asset_id
            WHERE dc.embedding IS NOT NULL
        """
        statement, parameters = bind_filter_conditions(
            sql,
            filters,
            suffix=" ORDER BY dc.embedding <=> CAST(:query_embedding AS vector) LIMIT :top_k",
        )
        parameters["query_embedding"] = vector_to_pgvector_literal(query_embedding)
        parameters["top_k"] = top_k

        result = await self._session.execute(statement, parameters)
        rows = result.mappings().all()
        return [retrieval_result_from_row(row) for row in rows]

    async def search_by_lexical(
        self,
        *,
        query: str,
        filters: RetrievalFilters,
        top_k: int,
    ) -> list[LexicalSearchResult]:
        if top_k <= 0:
            raise ValueError("top_k must be positive")
        if not query.strip():
            return []

        sql = """
            WITH lexical_query AS (
                SELECT plainto_tsquery('english', :lexical_query) AS tsquery
            )
            SELECT
                dc.id AS chunk_id,
                dc.source_record_id AS source_record_id,
                dc.document_asset_id AS document_asset_id,
                dc.page_number AS page_number,
                dc.table_id AS table_id,
                dc.row_range AS row_range,
                dc.chunk_key AS chunk_key,
                dc.text_content AS text_content,
                dc.metadata AS chunk_metadata,
                sr.source_system AS source_system,
                sr.source_record_id AS source_native_record_id,
                sr.source_url AS source_url,
                sr.retrieved_at AS source_retrieved_at,
                da.storage_uri AS document_storage_uri,
                da.file_name AS document_file_name,
                ts_rank_cd(
                    to_tsvector('english', coalesce(dc.text_content, '')),
                    lexical_query.tsquery
                ) AS score
            FROM document_chunk dc
            LEFT JOIN source_record sr ON sr.id = dc.source_record_id
            LEFT JOIN document_asset da ON da.id = dc.document_asset_id
            CROSS JOIN lexical_query
            WHERE to_tsvector('english', coalesce(dc.text_content, '')) @@ lexical_query.tsquery
        """
        statement, parameters = bind_filter_conditions(
            sql,
            filters,
            suffix=" ORDER BY score DESC, dc.id ASC LIMIT :top_k",
        )
        parameters["lexical_query"] = query
        parameters["top_k"] = top_k

        result = await self._session.execute(statement, parameters)
        rows = result.mappings().all()
        return [lexical_result_from_row(row) for row in rows]


def bind_filter_conditions(sql: str, filters: RetrievalFilters, *, suffix: str = ""):
    conditions: list[str] = []
    parameters: dict[str, object] = {}
    bind_parameters = []

    if filters.source_systems:
        conditions.append("sr.source_system IN :source_systems")
        parameters["source_systems"] = filters.source_systems
        bind_parameters.append(bindparam("source_systems", expanding=True))
    if filters.source_record_ids:
        conditions.append("dc.source_record_id IN :source_record_ids")
        parameters["source_record_ids"] = filters.source_record_ids
        bind_parameters.append(bindparam("source_record_ids", expanding=True))
    if filters.document_asset_ids:
        conditions.append("dc.document_asset_id IN :document_asset_ids")
        parameters["document_asset_ids"] = filters.document_asset_ids
        bind_parameters.append(bindparam("document_asset_ids", expanding=True))

    if conditions:
        sql = f"{sql} AND {' AND '.join(conditions)}"

    return text(f"{sql}{suffix}").bindparams(*bind_parameters), parameters


def retrieval_result_from_row(row) -> RetrievalSearchResult:
    distance = float(row["distance"])
    return RetrievalSearchResult(
        chunk_id=row["chunk_id"],
        source_record_id=row["source_record_id"],
        document_asset_id=row["document_asset_id"],
        page_number=row["page_number"],
        distance=distance,
        score=max(0.0, 1.0 - distance),
        text_content=row["text_content"],
        citation_metadata=citation_metadata_from_row(row),
    )


def lexical_result_from_row(row) -> LexicalSearchResult:
    return LexicalSearchResult(
        chunk_id=row["chunk_id"],
        source_record_id=row["source_record_id"],
        document_asset_id=row["document_asset_id"],
        page_number=row["page_number"],
        score=float(row["score"]),
        text_content=row["text_content"],
        citation_metadata=citation_metadata_from_row(row),
    )


def citation_metadata_from_row(row) -> dict[str, object]:
    return {
        "source_system": row["source_system"],
        "source_record_id": row["source_native_record_id"],
        "source_url": row["source_url"],
        "source_retrieved_at": (
            row["source_retrieved_at"].isoformat()
            if row["source_retrieved_at"] is not None
            else None
        ),
        "document_asset_id": str(row["document_asset_id"])
        if row["document_asset_id"] is not None
        else None,
        "document_storage_uri": row["document_storage_uri"],
        "document_file_name": row["document_file_name"],
        "chunk_id": str(row["chunk_id"]),
        "chunk_key": row["chunk_key"],
        "page_number": row["page_number"],
        "table_id": row["table_id"],
        "row_range": row["row_range"],
        "metadata": row["chunk_metadata"] or {},
    }


def status_value(status: object) -> str:
    return str(getattr(status, "value", status))
