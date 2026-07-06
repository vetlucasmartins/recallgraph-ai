from uuid import uuid4

import pytest

from recallgraph_api.retrieval.contracts import RetrievalFilters
from recallgraph_api.retrieval.embeddings import (
    DeterministicLocalEmbeddingAdapter,
    EmbeddingStatus,
    compute_embedding_input_hash,
    normalize_embedding_input,
)
from recallgraph_api.retrieval.search import (
    DocumentChunkRetrievalService,
    FullTextSearchBoundary,
    RetrievalSearchResult,
)


def test_deterministic_embedding_adapter_returns_stable_shape_and_hash() -> None:
    adapter = DeterministicLocalEmbeddingAdapter(dimension=16)

    first = adapter.embed("  Battery   overheating recall\n\nnotice ")
    second = adapter.embed("Battery overheating recall notice")

    assert first.status == EmbeddingStatus.SUCCESS
    assert first.model_name == "deterministic-local-hash-embedding"
    assert first.model_version == "v1"
    assert first.embedding_dim == 16
    assert first.normalized_input == "battery overheating recall notice"
    assert first.input_hash == second.input_hash
    assert first.vector == second.vector
    assert len(first.vector) == 16
    assert any(value != 0 for value in first.vector)


def test_embedding_input_hash_is_stable_after_normalization() -> None:
    assert normalize_embedding_input(" ACME\nBattery\tRecall ") == "acme battery recall"
    assert compute_embedding_input_hash(" ACME\nBattery\tRecall ") == compute_embedding_input_hash(
        "acme battery recall"
    )


def test_embedding_adapter_reports_empty_input_without_external_calls() -> None:
    result = DeterministicLocalEmbeddingAdapter(dimension=8).embed(" \n\t ")

    assert result.status == EmbeddingStatus.ERROR
    assert result.error == "empty_input"
    assert result.vector == ()


@pytest.mark.asyncio
async def test_retrieval_service_returns_trace_fields() -> None:
    adapter = DeterministicLocalEmbeddingAdapter(dimension=8)
    repository = InMemoryRetrievalRepository()
    service = DocumentChunkRetrievalService(adapter=adapter, repository=repository)

    response = await service.search(
        query="battery overheating",
        filters=RetrievalFilters(source_systems=("upload",)),
        top_k=2,
    )

    assert [result.chunk_id for result in response.results] == repository.result_ids
    assert response.trace.query == "battery overheating"
    assert response.trace.filters == {"source_systems": ["upload"]}
    assert response.trace.embedding_model == adapter.model_name
    assert response.trace.embedding_model_version == adapter.model_version
    assert response.trace.candidate_count == 3
    assert response.trace.returned_count == 2
    assert response.trace.latency_ms >= 0
    assert response.trace.source_chunk_ids == repository.result_ids


def test_full_text_search_boundary_documents_schema_gap() -> None:
    boundary = FullTextSearchBoundary()

    assert boundary.persisted_tsvector_ready is False
    assert boundary.expression_index_ready is True
    assert boundary.search_columns == ("document_chunk.text_content",)
    assert boundary.repository_method == "DocumentChunkRetrievalRepository.search_by_lexical"
    assert "tsvector" in boundary.next_schema_step


class InMemoryRetrievalRepository:
    def __init__(self) -> None:
        self.result_ids = [uuid4(), uuid4()]

    async def count_vector_candidates(self, filters: RetrievalFilters) -> int:
        assert filters.source_systems == ("upload",)
        return 3

    async def search_by_vector(
        self,
        *,
        query_embedding: tuple[float, ...],
        filters: RetrievalFilters,
        top_k: int,
    ) -> list[RetrievalSearchResult]:
        assert len(query_embedding) == 8
        assert filters.source_systems == ("upload",)
        assert top_k == 2
        source_record_id = uuid4()
        document_asset_id = uuid4()
        return [
            RetrievalSearchResult(
                chunk_id=self.result_ids[0],
                source_record_id=source_record_id,
                document_asset_id=document_asset_id,
                page_number=1,
                distance=0.1,
                score=0.9,
                text_content="Battery overheating recall notice",
                citation_metadata={"source_system": "upload", "page_number": 1},
            ),
            RetrievalSearchResult(
                chunk_id=self.result_ids[1],
                source_record_id=source_record_id,
                document_asset_id=document_asset_id,
                page_number=2,
                distance=0.2,
                score=0.8,
                text_content="Replacement guidance",
                citation_metadata={"source_system": "upload", "page_number": 2},
            ),
        ]
