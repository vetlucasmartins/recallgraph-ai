from __future__ import annotations

from uuid import UUID, uuid4

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.ext.asyncio import AsyncSession

from recallgraph_api.agents.persistence import AgentRunRepository
from recallgraph_api.agents.risk_investigation import RiskInvestigationWorkflow
from recallgraph_api.database import get_session
from recallgraph_api.observability.traces import LocalTraceCollector, TraceOperation
from recallgraph_api.retrieval.citations import DeterministicLexicalCitationVerifier
from recallgraph_api.retrieval.contracts import RetrievalFilters
from recallgraph_api.retrieval.embeddings import DeterministicLocalEmbeddingAdapter
from recallgraph_api.retrieval.hybrid import HybridRetrievalService
from recallgraph_api.retrieval.rag import BoundedRagAnswerService
from recallgraph_api.retrieval.reranking import DeterministicReranker
from recallgraph_api.retrieval.search import DocumentChunkRetrievalRepository

router = APIRouter(prefix="/agents", tags=["agents"])
SESSION_DEPENDENCY = Depends(get_session)


class RiskInvestigationRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    source_systems: list[str] = Field(default_factory=list, max_length=10)
    source_record_ids: list[UUID] = Field(default_factory=list, max_length=50)
    document_asset_ids: list[UUID] = Field(default_factory=list, max_length=50)
    company: str | None = Field(default=None, max_length=200)
    product: str | None = Field(default=None, max_length=200)
    entity: str | None = Field(default=None, max_length=200)
    top_k: int = Field(default=3, ge=1, le=20)
    candidate_pool_size: int = Field(default=20, ge=1, le=100)

    @field_validator("question")
    @classmethod
    def reject_blank_question(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("question must not be blank")
        return value


@router.post("/risk-investigations")
async def start_risk_investigation(
    request: RiskInvestigationRequest,
    session: AsyncSession = SESSION_DEPENDENCY,
) -> dict[str, object]:
    filters = RetrievalFilters(
        source_systems=tuple(request.source_systems),
        source_record_ids=tuple(request.source_record_ids),
        document_asset_ids=tuple(request.document_asset_ids),
    )
    workflow = create_risk_investigation_workflow(session)
    trace_collector = LocalTraceCollector(trace_id=f"risk-investigation-{uuid4()}")
    with trace_collector.capture_span(
        TraceOperation.API_RISK_INVESTIGATION,
        metadata={
            "question": request.question,
            "filters": filters.as_trace_dict(),
            "entity_filter_keys": tuple(entity_filters_from_request(request).keys()),
            "top_k": request.top_k,
            "candidate_pool_size": request.candidate_pool_size,
        },
    ) as api_span:
        state = await workflow.run(
            question=request.question,
            filters=filters,
            entity_filters=entity_filters_from_request(request),
            top_k=request.top_k,
            candidate_pool_size=request.candidate_pool_size,
            trace_collector=trace_collector,
        )
        api_span.set_metadata(
            workflow_status=state.status.value,
            node_count=len(state.node_sequence),
            citation_count=len(state.citations),
            human_review_required=state.human_review_required,
        )

    payload = state.as_dict()
    payload["local_trace"] = trace_collector.as_summary()
    return payload


def create_risk_investigation_workflow(session: AsyncSession) -> RiskInvestigationWorkflow:
    repository = DocumentChunkRetrievalRepository(session)
    hybrid_retriever = HybridRetrievalService(
        adapter=DeterministicLocalEmbeddingAdapter(),
        repository=repository,
    )
    rag_service = BoundedRagAnswerService(
        hybrid_retriever=hybrid_retriever,
        reranker=DeterministicReranker(),
        verifier=DeterministicLexicalCitationVerifier(),
    )
    return RiskInvestigationWorkflow(
        rag_service=rag_service,
        agent_run_repository=AgentRunRepository(session),
    )


def entity_filters_from_request(request: RiskInvestigationRequest) -> dict[str, str]:
    values = {
        "company": request.company,
        "product": request.product,
        "entity": request.entity,
    }
    return {key: value.strip() for key, value in values.items() if value and value.strip()}
