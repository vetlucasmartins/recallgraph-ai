from __future__ import annotations

from uuid import UUID, uuid4

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.ext.asyncio import AsyncSession

from recallgraph_api.database import get_session
from recallgraph_api.observability.traces import LocalTraceCollector, TraceOperation
from recallgraph_api.retrieval.citations import DeterministicLexicalCitationVerifier
from recallgraph_api.retrieval.contracts import RetrievalFilters
from recallgraph_api.retrieval.embeddings import DeterministicLocalEmbeddingAdapter
from recallgraph_api.retrieval.hybrid import HybridRetrievalService
from recallgraph_api.retrieval.rag import BoundedRagAnswerService
from recallgraph_api.retrieval.reranking import DeterministicReranker
from recallgraph_api.retrieval.search import DocumentChunkRetrievalRepository

router = APIRouter(prefix="/rag", tags=["rag"])
SESSION_DEPENDENCY = Depends(get_session)


class RagAnswerRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    source_systems: list[str] = Field(default_factory=list, max_length=10)
    source_record_ids: list[UUID] = Field(default_factory=list, max_length=50)
    document_asset_ids: list[UUID] = Field(default_factory=list, max_length=50)
    top_k: int = Field(default=3, ge=1, le=20)
    candidate_pool_size: int = Field(default=20, ge=1, le=100)

    @field_validator("question")
    @classmethod
    def reject_blank_question(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("question must not be blank")
        return value


@router.post("/answer")
async def answer_rag_question(
    request: RagAnswerRequest,
    session: AsyncSession = SESSION_DEPENDENCY,
) -> dict[str, object]:
    filters = RetrievalFilters(
        source_systems=tuple(request.source_systems),
        source_record_ids=tuple(request.source_record_ids),
        document_asset_ids=tuple(request.document_asset_ids),
    )
    repository = DocumentChunkRetrievalRepository(session)
    hybrid_retriever = HybridRetrievalService(
        adapter=DeterministicLocalEmbeddingAdapter(),
        repository=repository,
    )
    answer_service = BoundedRagAnswerService(
        hybrid_retriever=hybrid_retriever,
        reranker=DeterministicReranker(),
        verifier=DeterministicLexicalCitationVerifier(),
    )
    trace_collector = LocalTraceCollector(trace_id=f"rag-answer-{uuid4()}")
    with trace_collector.capture_span(
        TraceOperation.API_RAG_ANSWER,
        metadata={
            "question": request.question,
            "filters": filters.as_trace_dict(),
            "top_k": request.top_k,
            "candidate_pool_size": request.candidate_pool_size,
        },
    ) as api_span:
        response = await answer_service.answer(
            question=request.question,
            filters=filters,
            top_k=request.top_k,
            candidate_pool_size=request.candidate_pool_size,
            trace_collector=trace_collector,
            parent_span_id=api_span.span_id,
        )
        api_span.set_metadata(
            rag_status=response.status.value,
            citation_count=len(response.citations),
        )

    payload = response.as_dict()
    trace = payload.get("trace")
    if isinstance(trace, dict):
        trace["local_trace"] = trace_collector.as_summary()
    return payload
