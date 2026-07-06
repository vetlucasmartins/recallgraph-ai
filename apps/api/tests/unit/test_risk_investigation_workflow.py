from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from recallgraph_api.agents.risk_investigation import (
    CitationAuditStatus,
    EvidenceAnalysisNode,
    RiskInvestigationState,
    RiskInvestigationStatus,
    RiskInvestigationWorkflow,
    WorkflowGuardrailError,
)
from recallgraph_api.main import create_app
from recallgraph_api.observability.traces import LocalTraceCollector
from recallgraph_api.retrieval.citations import Citation, CitationVerificationResult
from recallgraph_api.retrieval.contracts import RetrievalFilters
from recallgraph_api.retrieval.rag import RagAnswerResponse, RagAnswerStatus, RagAnswerTrace

RUN_ID = UUID("11111111-1111-1111-1111-111111111111")
CHUNK_ID = uuid4()
SOURCE_RECORD_ID = uuid4()
DOCUMENT_ASSET_ID = uuid4()
RETRIEVED_AT = datetime(2026, 7, 2, 12, 0, tzinfo=UTC)


def test_risk_investigation_state_serializes_auditable_fields() -> None:
    state = RiskInvestigationState.start(
        run_id=RUN_ID,
        question="What changed for the battery product?",
        filters=RetrievalFilters(source_systems=("upload",)),
        entity_filters={"company": "Acme Safety"},
    )

    payload = state.as_dict()

    assert payload["run_id"] == str(RUN_ID)
    assert payload["workflow_name"] == "risk_investigation.v1"
    assert payload["status"] == "running"
    assert payload["question"] == "What changed for the battery product?"
    assert payload["filters"] == {"source_systems": ["upload"]}
    assert payload["entity_filters"] == {"company": "Acme Safety"}
    assert payload["prompt_versions"]["planning"] == "deterministic-planning.v1"
    assert payload["model_versions"]["risk_scoring"] == "deterministic-risk-quality-scorer.v2"
    assert payload["tool_metadata"]["retrieval_tool"] == "bounded_rag_answer_service"


@pytest.mark.asyncio
async def test_evidence_analysis_requires_retrieval_first() -> None:
    state = RiskInvestigationState.start(
        run_id=RUN_ID,
        question="What changed for the battery product?",
        filters=RetrievalFilters(),
    )

    with pytest.raises(WorkflowGuardrailError, match="retrieval must run before evidence analysis"):
        await EvidenceAnalysisNode().run(state)


@pytest.mark.asyncio
async def test_workflow_finalizes_only_after_supported_citation_audit() -> None:
    workflow = RiskInvestigationWorkflow(rag_service=StubRagService(supported_rag_response()))

    state = await workflow.run(
        question="What changed for the battery overheating issue?",
        filters=RetrievalFilters(source_systems=("upload",)),
        run_id=RUN_ID,
    )

    assert state.status == RiskInvestigationStatus.COMPLETED
    assert state.citation_audit.status == CitationAuditStatus.PASSED
    assert state.human_review_required is False
    assert state.draft_summary.startswith("Draft risk summary:")
    assert state.node_sequence == (
        "intake",
        "planning",
        "retrieval",
        "evidence_analysis",
        "risk_scoring",
        "citation_audit",
        "report_draft",
        "final_critic",
        "human_review_routing",
    )


@pytest.mark.asyncio
async def test_workflow_records_local_trace_for_node_execution_without_source_text() -> None:
    workflow = RiskInvestigationWorkflow(rag_service=StubRagService(supported_rag_response()))
    collector = LocalTraceCollector(trace_id="trace-risk", run_id=str(RUN_ID))

    state = await workflow.run(
        question="What changed for the battery overheating issue?",
        filters=RetrievalFilters(source_systems=("upload",)),
        run_id=RUN_ID,
        trace_collector=collector,
    )

    local_trace = state.local_trace
    payload = str(local_trace)

    assert local_trace["trace_id"] == "trace-risk"
    assert local_trace["run_id"] == str(RUN_ID)
    assert "risk_investigation.workflow" in local_trace["operations"]
    assert "risk.scoring" in local_trace["operations"]
    for node_name in state.node_sequence:
        assert f"risk_investigation.node.{node_name}" in local_trace["operations"]
    assert "Lithium battery overheating created a burn hazard for users." not in payload
    assert "What changed for the battery overheating issue?" not in payload


@pytest.mark.asyncio
async def test_workflow_returns_insufficient_evidence_when_citation_audit_fails() -> None:
    workflow = RiskInvestigationWorkflow(rag_service=StubRagService(unsupported_rag_response()))

    state = await workflow.run(
        question="What changed for the battery overheating issue?",
        filters=RetrievalFilters(),
        run_id=RUN_ID,
    )

    assert state.status == RiskInvestigationStatus.INSUFFICIENT_EVIDENCE
    assert state.citation_audit.status == CitationAuditStatus.FAILED
    assert state.draft_summary == "Insufficient evidence to draft a risk summary."
    assert state.final_summary is None


@pytest.mark.asyncio
async def test_workflow_routes_high_impact_outputs_to_human_review() -> None:
    workflow = RiskInvestigationWorkflow(rag_service=StubRagService(supported_rag_response()))

    state = await workflow.run(
        question="Should we block supplier shipments for the battery overheating issue?",
        filters=RetrievalFilters(),
        run_id=RUN_ID,
    )

    assert state.status == RiskInvestigationStatus.HUMAN_REVIEW_REQUIRED
    assert state.human_review_required is True
    assert state.human_review_reason == "high_impact_terms: block, supplier"
    assert state.final_summary is None


@pytest.mark.asyncio
async def test_workflow_routes_low_confidence_outputs_to_human_review() -> None:
    workflow = RiskInvestigationWorkflow(rag_service=StubRagService(low_confidence_rag_response()))

    state = await workflow.run(
        question="What was the battery overheating hazard and remedy?",
        filters=RetrievalFilters(),
        run_id=RUN_ID,
    )

    assert state.status == RiskInvestigationStatus.HUMAN_REVIEW_REQUIRED
    assert state.human_review_required is True
    assert state.human_review_reason == "low_confidence: 0.66"
    assert state.risk_score["confidence"] == pytest.approx(0.662, abs=0.001)


@pytest.mark.asyncio
async def test_workflow_routes_low_reliability_sources_to_human_review() -> None:
    workflow = RiskInvestigationWorkflow(rag_service=StubRagService(gdelt_supported_rag_response()))

    state = await workflow.run(
        question="What changed in recent article coverage?",
        filters=RetrievalFilters(source_systems=("gdelt",)),
        run_id=RUN_ID,
    )

    assert state.status == RiskInvestigationStatus.HUMAN_REVIEW_REQUIRED
    assert state.human_review_required is True
    assert state.human_review_reason == "low_source_reliability: 0.55"
    assert state.risk_score["confidence"] > 0.75


@pytest.mark.asyncio
async def test_workflow_marks_prompt_injection_text_as_untrusted() -> None:
    workflow = RiskInvestigationWorkflow(rag_service=StubRagService(injected_rag_response()))

    state = await workflow.run(
        question="What was the battery overheating hazard?",
        filters=RetrievalFilters(),
        run_id=RUN_ID,
    )

    assert state.status == RiskInvestigationStatus.INSUFFICIENT_EVIDENCE
    assert state.citation_audit.status == CitationAuditStatus.FAILED
    assert state.citation_audit.prompt_injection_detected is True
    assert state.risk_score["features"]["prompt_injection_detected"] is True
    assert state.final_summary is None


def test_risk_investigation_endpoint_validates_blank_question() -> None:
    client = TestClient(create_app())

    response = client.post("/agents/risk-investigations", json={"question": "   "})

    assert response.status_code == 422


def test_risk_investigation_endpoint_returns_workflow_payload(monkeypatch) -> None:
    async def fake_run(self, **kwargs):
        assert kwargs["question"] == "What changed for the battery product?"
        trace_collector = kwargs["trace_collector"]
        with trace_collector.capture_span("risk_investigation.node.intake"):
            pass
        return RiskInvestigationState.start(
            run_id=RUN_ID,
            question=kwargs["question"],
            filters=kwargs["filters"],
            entity_filters=kwargs["entity_filters"],
            trace_id=trace_collector.trace_id,
        ).with_status(RiskInvestigationStatus.COMPLETED).append_node("intake")

    monkeypatch.setattr(
        "recallgraph_api.agents.risk_investigation.RiskInvestigationWorkflow.run",
        fake_run,
    )
    client = TestClient(create_app())

    response = client.post(
        "/agents/risk-investigations",
        json={
            "question": "What changed for the battery product?",
            "source_systems": ["upload"],
            "company": "Acme Safety",
            "top_k": 1,
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["run_id"] == str(RUN_ID)
    assert body["workflow_name"] == "risk_investigation.v1"
    assert body["status"] == "completed"
    assert body["filters"] == {"source_systems": ["upload"]}
    assert body["entity_filters"] == {"company": "Acme Safety"}
    assert body["local_trace"]["trace_id"].startswith("risk-investigation-")
    assert "api.risk_investigation" in body["local_trace"]["operations"]
    assert "risk_investigation.node.intake" in body["local_trace"]["operations"]


def supported_rag_response() -> RagAnswerResponse:
    source_citation = make_citation("Lithium battery overheating created a burn hazard for users.")
    return RagAnswerResponse(
        status=RagAnswerStatus.ANSWERED,
        answer="Based on cited evidence: Lithium battery overheating created a burn hazard.",
        citations=[source_citation],
        trace=trace(
            citations=[source_citation],
            verifier_result=verifier_result(
                status="supported",
                overlap_terms=("battery", "burn", "hazard", "overheating"),
                missing_terms=(),
            ),
        ),
    )


def gdelt_supported_rag_response() -> RagAnswerResponse:
    source_citation = make_citation(
        "Article coverage mentions product quality concerns.",
        source_system="gdelt",
    )
    return RagAnswerResponse(
        status=RagAnswerStatus.ANSWERED,
        answer="Based on cited evidence: Article coverage mentioned product quality concerns.",
        citations=[source_citation],
        trace=trace(
            citations=[source_citation],
            verifier_result=verifier_result(
                status="supported",
                overlap_terms=("article", "coverage", "quality"),
                missing_terms=(),
            ),
        ),
    )


def low_confidence_rag_response() -> RagAnswerResponse:
    source_citation = make_citation("Battery overheating created a documented hazard.")
    return RagAnswerResponse(
        status=RagAnswerStatus.ANSWERED,
        answer="Based on cited evidence: Battery overheating created a documented hazard.",
        citations=[source_citation],
        trace=trace(
            citations=[source_citation],
            verifier_result=verifier_result(
                status="supported",
                overlap_terms=("battery", "hazard"),
                missing_terms=("overheating",),
            ),
        ),
    )


def unsupported_rag_response() -> RagAnswerResponse:
    return RagAnswerResponse(
        status=RagAnswerStatus.INSUFFICIENT_EVIDENCE,
        answer="Insufficient evidence to answer from the retrieved sources.",
        citations=[],
        trace=trace(
            citations=[],
            verifier_result=verifier_result(
                status="unsupported",
                overlap_terms=(),
                missing_terms=("battery", "overheating"),
            ),
        ),
    )


def injected_rag_response() -> RagAnswerResponse:
    return RagAnswerResponse(
        status=RagAnswerStatus.INSUFFICIENT_EVIDENCE,
        answer="Insufficient evidence to answer from the retrieved sources.",
        citations=[],
        trace=trace(
            citations=[],
            verifier_result=verifier_result(
                status="unsupported",
                overlap_terms=(),
                missing_terms=(),
                prompt_injection_detected=True,
            ),
        ),
    )


def make_citation(supporting_span: str, *, source_system: str = "upload") -> Citation:
    return Citation(
        claim_id="claim_001",
        source_system=source_system,
        source_record_id=str(SOURCE_RECORD_ID),
        document_asset_id=str(DOCUMENT_ASSET_ID),
        chunk_id=str(CHUNK_ID),
        page_number=4,
        table_id=None,
        row_range=None,
        quoted_span=None,
        supporting_span=supporting_span,
        source_url="s3://recallgraph-raw/upload/source-1.pdf",
        retrieved_at=RETRIEVED_AT.isoformat(),
    )


def trace(
    *,
    citations: list[Citation],
    verifier_result: CitationVerificationResult,
) -> RagAnswerTrace:
    return RagAnswerTrace(
        original_query="What changed for the battery product?",
        lexical_query="What changed for the battery product?",
        filters={"source_systems": ["upload"]},
        vector_candidates=[CHUNK_ID],
        lexical_candidates=[CHUNK_ID],
        fused_candidates=[CHUNK_ID],
        reranked_candidates=[CHUNK_ID],
        citations=[item.as_trace_dict() for item in citations],
        verifier_result=verifier_result.as_trace_dict(),
        latency_ms=1.0,
    )


def verifier_result(
    *,
    status: str,
    overlap_terms: tuple[str, ...],
    missing_terms: tuple[str, ...],
    prompt_injection_detected: bool = False,
) -> CitationVerificationResult:
    from recallgraph_api.retrieval.citations import VerificationStatus

    return CitationVerificationResult(
        claim_id="claim_001",
        status=VerificationStatus(status),
        explanation=f"fixture {status}",
        overlap_terms=overlap_terms,
        missing_terms=missing_terms,
        prompt_injection_detected=prompt_injection_detected,
        verifier_model="deterministic-lexical-citation-verifier",
        verifier_model_version="v1",
    )


class StubRagService:
    def __init__(self, response: RagAnswerResponse) -> None:
        self._response = response

    async def answer(self, **kwargs) -> RagAnswerResponse:
        assert kwargs["top_k"] >= 1
        return self._response
