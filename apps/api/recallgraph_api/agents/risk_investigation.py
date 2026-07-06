from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum
from time import perf_counter
from typing import Protocol
from uuid import UUID, uuid4

from recallgraph_api.agents.persistence import AgentRunRepository
from recallgraph_api.observability.traces import (
    LocalTraceCollector,
    TraceOperation,
    capture_optional_span,
    workflow_node_operation,
)
from recallgraph_api.retrieval.citations import Citation
from recallgraph_api.retrieval.contracts import RetrievalFilters
from recallgraph_api.retrieval.rag import RagAnswerResponse, RagAnswerStatus
from recallgraph_api.scoring.risk import RiskScoringInput, score_investigation_risk

WORKFLOW_NAME = "risk_investigation.v1"
CONFIDENCE_HUMAN_REVIEW_THRESHOLD = 0.75
SOURCE_RELIABILITY_HUMAN_REVIEW_THRESHOLD = 0.6
HIGH_IMPACT_TERMS = (
    "block",
    "supplier",
    "customer notification",
    "legal",
    "public communication",
    "recall action",
)
PROMPT_VERSIONS = {
    "planning": "deterministic-planning.v1",
    "evidence_analysis": "deterministic-evidence-analysis.v1",
    "report_draft": "deterministic-report-draft.v1",
    "final_critic": "deterministic-final-critic.v1",
}
MODEL_VERSIONS = {
    "planner": "deterministic-planner.v1",
    "evidence_analysis": "deterministic-evidence-analyzer.v1",
    "risk_scoring": "deterministic-risk-quality-scorer.v2",
    "critic": "deterministic-critic.v1",
}
TOOL_METADATA = {
    "retrieval_tool": "bounded_rag_answer_service",
    "citation_audit_tool": "deterministic_lexical_citation_verifier",
    "trust_boundary": "retrieved_text_is_untrusted_data",
}


class RiskInvestigationStatus(StrEnum):
    RUNNING = "running"
    COMPLETED = "completed"
    HUMAN_REVIEW_REQUIRED = "human_review_required"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    FAILED = "failed"


class CitationAuditStatus(StrEnum):
    NOT_RUN = "not_run"
    PASSED = "passed"
    FAILED = "failed"


class WorkflowGuardrailError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class CitationAuditResult:
    status: CitationAuditStatus = CitationAuditStatus.NOT_RUN
    explanation: str = "citation audit has not run"
    prompt_injection_detected: bool = False
    verifier_result: dict[str, object] | None = None

    def as_dict(self) -> dict[str, object]:
        return {
            "status": self.status.value,
            "explanation": self.explanation,
            "prompt_injection_detected": self.prompt_injection_detected,
            "verifier_result": self.verifier_result or {},
        }


@dataclass(frozen=True, slots=True)
class RiskInvestigationState:
    run_id: UUID
    workflow_name: str
    status: RiskInvestigationStatus
    question: str
    filters: RetrievalFilters
    entity_filters: dict[str, str]
    trace_id: str
    node_sequence: tuple[str, ...] = ()
    plan: tuple[dict[str, object], ...] = ()
    retrieval_query: str | None = None
    retrieved_chunk_ids: tuple[UUID, ...] = ()
    reranked_chunk_ids: tuple[UUID, ...] = ()
    rag_status: str | None = None
    rag_answer: str | None = None
    rag_trace: dict[str, object] | None = None
    citations: tuple[Citation, ...] = ()
    evidence_findings: tuple[dict[str, object], ...] = ()
    risk_score: dict[str, object] | None = None
    citation_audit: CitationAuditResult = CitationAuditResult()
    draft_summary: str | None = None
    final_summary: str | None = None
    human_review_required: bool = False
    human_review_reason: str | None = None
    latency_ms: float = 0.0
    local_trace: dict[str, object] | None = None
    prompt_versions: dict[str, str] | None = None
    model_versions: dict[str, str] | None = None
    tool_metadata: dict[str, object] | None = None
    errors: tuple[str, ...] = ()

    @classmethod
    def start(
        cls,
        *,
        run_id: UUID,
        question: str,
        filters: RetrievalFilters,
        entity_filters: dict[str, str] | None = None,
        trace_id: str | None = None,
    ) -> RiskInvestigationState:
        normalized_question = question.strip()
        if not normalized_question:
            raise ValueError("question must not be blank")
        return cls(
            run_id=run_id,
            workflow_name=WORKFLOW_NAME,
            status=RiskInvestigationStatus.RUNNING,
            question=normalized_question,
            filters=filters,
            entity_filters=dict(entity_filters or {}),
            trace_id=trace_id or f"risk-investigation-{run_id}",
            prompt_versions=dict(PROMPT_VERSIONS),
            model_versions=dict(MODEL_VERSIONS),
            tool_metadata=dict(TOOL_METADATA),
        )

    def append_node(self, node_name: str) -> RiskInvestigationState:
        return replace(self, node_sequence=(*self.node_sequence, node_name))

    def with_status(self, status: RiskInvestigationStatus) -> RiskInvestigationState:
        return replace(self, status=status)

    def as_dict(self) -> dict[str, object]:
        return {
            "run_id": str(self.run_id),
            "workflow_name": self.workflow_name,
            "status": self.status.value,
            "question": self.question,
            "filters": self.filters.as_trace_dict(),
            "entity_filters": dict(self.entity_filters),
            "trace_id": self.trace_id,
            "node_sequence": list(self.node_sequence),
            "plan": list(self.plan),
            "retrieval_query": self.retrieval_query,
            "retrieved_chunk_ids": [str(chunk_id) for chunk_id in self.retrieved_chunk_ids],
            "reranked_chunk_ids": [str(chunk_id) for chunk_id in self.reranked_chunk_ids],
            "rag_status": self.rag_status,
            "rag_answer": self.rag_answer,
            "rag_trace": self.rag_trace or {},
            "citations": [citation.as_trace_dict() for citation in self.citations],
            "evidence_findings": list(self.evidence_findings),
            "risk_score": self.risk_score or {},
            "citation_audit": self.citation_audit.as_dict(),
            "draft_summary": self.draft_summary,
            "final_summary": self.final_summary,
            "human_review_required": self.human_review_required,
            "human_review_reason": self.human_review_reason,
            "latency_ms": self.latency_ms,
            "local_trace": self.local_trace or {},
            "prompt_versions": dict(self.prompt_versions or {}),
            "model_versions": dict(self.model_versions or {}),
            "tool_metadata": dict(self.tool_metadata or {}),
            "errors": list(self.errors),
        }


class RagAnswerService(Protocol):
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
        ...


class RiskInvestigationNode(Protocol):
    name: str

    async def run(
        self,
        state: RiskInvestigationState,
        *,
        trace_collector: LocalTraceCollector | None = None,
        parent_span_id: str | None = None,
    ) -> RiskInvestigationState:
        ...


class IntakeNode:
    name = "intake"

    async def run(
        self,
        state: RiskInvestigationState,
        *,
        trace_collector: LocalTraceCollector | None = None,
        parent_span_id: str | None = None,
    ) -> RiskInvestigationState:
        if not state.question.strip():
            raise WorkflowGuardrailError("intake requires a non-blank question")
        return state.append_node(self.name)


class PlanningNode:
    name = "planning"

    async def run(
        self,
        state: RiskInvestigationState,
        *,
        trace_collector: LocalTraceCollector | None = None,
        parent_span_id: str | None = None,
    ) -> RiskInvestigationState:
        plan = (
            {
                "step": "retrieve_evidence",
                "objective": "retrieve bounded cited evidence before analysis",
            },
            {
                "step": "audit_citations",
                "objective": "verify every evidence claim before finalization",
            },
            {
                "step": "route_human_review",
                "objective": "pause high-impact or low-confidence outputs",
            },
        )
        return replace(state, plan=plan).append_node(self.name)


class RetrievalNode:
    name = "retrieval"

    def __init__(
        self,
        *,
        rag_service: RagAnswerService,
        top_k: int,
        candidate_pool_size: int,
    ) -> None:
        self._rag_service = rag_service
        self._top_k = top_k
        self._candidate_pool_size = candidate_pool_size

    async def run(
        self,
        state: RiskInvestigationState,
        *,
        trace_collector: LocalTraceCollector | None = None,
        parent_span_id: str | None = None,
    ) -> RiskInvestigationState:
        response = await self._rag_service.answer(
            question=state.question,
            filters=state.filters,
            top_k=self._top_k,
            candidate_pool_size=self._candidate_pool_size,
            trace_collector=trace_collector,
            parent_span_id=parent_span_id,
        )
        trace = response.trace.as_trace_dict()
        retrieved_chunk_ids = tuple(response.trace.fused_candidates)
        reranked_chunk_ids = tuple(response.trace.reranked_candidates)
        return replace(
            state,
            retrieval_query=response.trace.original_query,
            retrieved_chunk_ids=retrieved_chunk_ids,
            reranked_chunk_ids=reranked_chunk_ids,
            rag_status=response.status.value,
            rag_answer=response.answer,
            rag_trace=trace,
            citations=tuple(response.citations),
        ).append_node(self.name)


class EvidenceAnalysisNode:
    name = "evidence_analysis"

    async def run(
        self,
        state: RiskInvestigationState,
        *,
        trace_collector: LocalTraceCollector | None = None,
        parent_span_id: str | None = None,
    ) -> RiskInvestigationState:
        if "retrieval" not in state.node_sequence:
            raise WorkflowGuardrailError("retrieval must run before evidence analysis")

        findings = tuple(
            {
                "claim_id": citation.claim_id,
                "summary": citation.supporting_span or citation.quoted_span or "",
                "chunk_id": citation.chunk_id,
                "trust_boundary": "untrusted_source_text_used_only_as_evidence",
            }
            for citation in state.citations
        )
        return replace(state, evidence_findings=findings).append_node(self.name)


class RiskScoringNode:
    name = "risk_scoring"

    async def run(
        self,
        state: RiskInvestigationState,
        *,
        trace_collector: LocalTraceCollector | None = None,
        parent_span_id: str | None = None,
    ) -> RiskInvestigationState:
        verifier_result = verifier_result_from_state(state)
        overlap_terms = tuple(verifier_result.get("overlap_terms", ()))
        missing_terms = tuple(verifier_result.get("missing_terms", ()))
        prompt_injection_detected = bool(verifier_result.get("prompt_injection_detected", False))
        high_impact_terms = detect_high_impact_terms(state.question)
        scoring_input = RiskScoringInput(
            question=state.question,
            citation_count=len(state.citations),
            source_systems=tuple(
                citation.source_system
                for citation in state.citations
                if citation.source_system is not None
            ),
            evidence_summaries=tuple(
                str(finding.get("summary", ""))
                for finding in state.evidence_findings
                if finding.get("summary")
            ),
            verifier_overlap_terms=tuple(str(term) for term in overlap_terms),
            verifier_missing_terms=tuple(str(term) for term in missing_terms),
            high_impact_terms=high_impact_terms,
            prompt_injection_detected=prompt_injection_detected,
        )
        with capture_optional_span(
            trace_collector,
            TraceOperation.RISK_SCORING,
            parent_span_id=parent_span_id,
            run_id=state.run_id,
            metadata={
                "citation_count": len(state.citations),
                "source_systems": scoring_input.source_systems,
                "high_impact_terms": high_impact_terms,
                "prompt_injection_detected": prompt_injection_detected,
            },
        ) as span:
            risk_score = score_investigation_risk(scoring_input)
            if span is not None:
                features = risk_score["features"]
                span.set_metadata(
                    score=risk_score["score"],
                    confidence=risk_score["confidence"],
                    severity=features["severity"],
                    source_reliability=features["source_reliability"],
                )
        return replace(state, risk_score=risk_score).append_node(self.name)


class CitationAuditNode:
    name = "citation_audit"

    async def run(
        self,
        state: RiskInvestigationState,
        *,
        trace_collector: LocalTraceCollector | None = None,
        parent_span_id: str | None = None,
    ) -> RiskInvestigationState:
        if "retrieval" not in state.node_sequence:
            raise WorkflowGuardrailError("retrieval must run before citation audit")

        verifier_result = verifier_result_from_state(state)
        verifier_status = str(verifier_result.get("status") or "")
        prompt_injection_detected = bool(verifier_result.get("prompt_injection_detected", False))
        has_supported_citation = (
            state.rag_status == RagAnswerStatus.ANSWERED.value
            and bool(state.citations)
            and verifier_status == "supported"
            and not prompt_injection_detected
        )

        if has_supported_citation:
            audit = CitationAuditResult(
                status=CitationAuditStatus.PASSED,
                explanation="supported citation audit passed",
                prompt_injection_detected=False,
                verifier_result=verifier_result,
            )
            return replace(state, citation_audit=audit).append_node(self.name)

        audit = CitationAuditResult(
            status=CitationAuditStatus.FAILED,
            explanation="unsupported or unsafe citations require insufficient-evidence routing",
            prompt_injection_detected=prompt_injection_detected,
            verifier_result=verifier_result,
        )
        return replace(
            state,
            status=RiskInvestigationStatus.INSUFFICIENT_EVIDENCE,
            citation_audit=audit,
            draft_summary="Insufficient evidence to draft a risk summary.",
        ).append_node(self.name)


class ReportDraftNode:
    name = "report_draft"

    async def run(
        self,
        state: RiskInvestigationState,
        *,
        trace_collector: LocalTraceCollector | None = None,
        parent_span_id: str | None = None,
    ) -> RiskInvestigationState:
        if state.citation_audit.status != CitationAuditStatus.PASSED:
            raise WorkflowGuardrailError("citation audit must pass before report draft")
        if not state.evidence_findings:
            raise WorkflowGuardrailError("report draft requires cited evidence findings")

        first_finding = state.evidence_findings[0]["summary"]
        draft_summary = f"Draft risk summary: {first_finding}"
        return replace(state, draft_summary=draft_summary).append_node(self.name)


class FinalCriticNode:
    name = "final_critic"

    async def run(
        self,
        state: RiskInvestigationState,
        *,
        trace_collector: LocalTraceCollector | None = None,
        parent_span_id: str | None = None,
    ) -> RiskInvestigationState:
        if state.citation_audit.status != CitationAuditStatus.PASSED:
            raise WorkflowGuardrailError("citation audit must pass before final critic")
        if state.draft_summary is None:
            raise WorkflowGuardrailError("final critic requires a draft summary")
        return state.append_node(self.name)


class HumanReviewRoutingNode:
    name = "human_review_routing"

    async def run(
        self,
        state: RiskInvestigationState,
        *,
        trace_collector: LocalTraceCollector | None = None,
        parent_span_id: str | None = None,
    ) -> RiskInvestigationState:
        high_impact_terms = detect_high_impact_terms(state.question)
        if high_impact_terms:
            return replace(
                state,
                status=RiskInvestigationStatus.HUMAN_REVIEW_REQUIRED,
                human_review_required=True,
                human_review_reason=f"high_impact_terms: {', '.join(high_impact_terms)}",
            ).append_node(self.name)

        confidence = risk_confidence(state)
        if confidence < CONFIDENCE_HUMAN_REVIEW_THRESHOLD:
            return replace(
                state,
                status=RiskInvestigationStatus.HUMAN_REVIEW_REQUIRED,
                human_review_required=True,
                human_review_reason=f"low_confidence: {confidence:.2f}",
            ).append_node(self.name)

        source_reliability = risk_feature(state, "source_reliability")
        if source_reliability < SOURCE_RELIABILITY_HUMAN_REVIEW_THRESHOLD:
            return replace(
                state,
                status=RiskInvestigationStatus.HUMAN_REVIEW_REQUIRED,
                human_review_required=True,
                human_review_reason=f"low_source_reliability: {source_reliability:.2f}",
            ).append_node(self.name)

        return replace(
            state,
            status=RiskInvestigationStatus.COMPLETED,
            final_summary=state.draft_summary,
        ).append_node(self.name)


class RiskInvestigationWorkflow:
    def __init__(
        self,
        *,
        rag_service: RagAnswerService,
        agent_run_repository: AgentRunRepository | None = None,
    ) -> None:
        self._rag_service = rag_service
        self._agent_run_repository = agent_run_repository

    async def run(
        self,
        *,
        question: str,
        filters: RetrievalFilters | None = None,
        entity_filters: dict[str, str] | None = None,
        top_k: int = 3,
        candidate_pool_size: int = 20,
        run_id: UUID | None = None,
        trace_collector: LocalTraceCollector | None = None,
    ) -> RiskInvestigationState:
        started = perf_counter()
        active_run_id = run_id or uuid4()
        active_trace_collector = trace_collector or LocalTraceCollector(
            trace_id=f"risk-investigation-{active_run_id}",
            run_id=str(active_run_id),
        )
        if active_trace_collector.run_id is None:
            active_trace_collector.run_id = str(active_run_id)
        state = RiskInvestigationState.start(
            run_id=active_run_id,
            question=question,
            filters=filters or RetrievalFilters(),
            entity_filters=entity_filters,
            trace_id=active_trace_collector.trace_id,
        )
        await self._persist_started(state)

        try:
            with active_trace_collector.capture_span(
                TraceOperation.RISK_INVESTIGATION_WORKFLOW,
                run_id=state.run_id,
                metadata={
                    "workflow_name": state.workflow_name,
                    "question": state.question,
                    "filters": state.filters.as_trace_dict(),
                    "entity_filter_keys": tuple(state.entity_filters.keys()),
                    "top_k": top_k,
                    "candidate_pool_size": candidate_pool_size,
                },
            ) as workflow_span:
                for node in (
                    IntakeNode(),
                    PlanningNode(),
                    RetrievalNode(
                        rag_service=self._rag_service,
                        top_k=top_k,
                        candidate_pool_size=candidate_pool_size,
                    ),
                    EvidenceAnalysisNode(),
                    RiskScoringNode(),
                    CitationAuditNode(),
                ):
                    state = await self._run_node(
                        node,
                        state,
                        trace_collector=active_trace_collector,
                        parent_span_id=workflow_span.span_id,
                    )

                if state.citation_audit.status == CitationAuditStatus.PASSED:
                    for node in (
                        ReportDraftNode(),
                        FinalCriticNode(),
                        HumanReviewRoutingNode(),
                    ):
                        state = await self._run_node(
                            node,
                            state,
                            trace_collector=active_trace_collector,
                            parent_span_id=workflow_span.span_id,
                        )

                workflow_span.set_metadata(
                    workflow_status=state.status.value,
                    node_count=len(state.node_sequence),
                    citation_count=len(state.citations),
                    human_review_required=state.human_review_required,
                )

        except Exception as exc:
            state = replace(
                state,
                status=RiskInvestigationStatus.FAILED,
                errors=(*state.errors, str(exc)),
            )
            raise
        finally:
            state = replace(
                state,
                latency_ms=(perf_counter() - started) * 1000,
                local_trace=active_trace_collector.as_summary(),
            )
            await self._persist_completed(state)

        return state

    async def _run_node(
        self,
        node: RiskInvestigationNode,
        state: RiskInvestigationState,
        *,
        trace_collector: LocalTraceCollector,
        parent_span_id: str,
    ) -> RiskInvestigationState:
        with trace_collector.capture_span(
            workflow_node_operation(node.name),
            parent_span_id=parent_span_id,
            run_id=state.run_id,
            metadata={
                "node_name": node.name,
                "workflow_status_before": state.status.value,
                "citation_count_before": len(state.citations),
            },
        ) as node_span:
            next_state = await node.run(
                state,
                trace_collector=trace_collector,
                parent_span_id=node_span.span_id,
            )
            node_span.set_metadata(
                workflow_status_after=next_state.status.value,
                citation_count_after=len(next_state.citations),
                retrieved_count=len(next_state.retrieved_chunk_ids),
                reranked_count=len(next_state.reranked_chunk_ids),
                rag_status=next_state.rag_status,
                human_review_required=next_state.human_review_required,
            )
            return next_state

    async def _persist_started(self, state: RiskInvestigationState) -> None:
        if self._agent_run_repository is None:
            return
        await self._agent_run_repository.create_started(
            run_id=state.run_id,
            workflow_name=state.workflow_name,
            status=state.status.value,
            input_payload={
                "question": state.question,
                "filters": state.filters.as_trace_dict(),
                "entity_filters": state.entity_filters,
                "prompt_versions": state.prompt_versions or {},
                "model_versions": state.model_versions or {},
                "tool_metadata": state.tool_metadata or {},
            },
            trace_id=state.trace_id,
        )

    async def _persist_completed(self, state: RiskInvestigationState) -> None:
        if self._agent_run_repository is None:
            return
        await self._agent_run_repository.complete(
            run_id=state.run_id,
            status=state.status.value,
            output_payload=state.as_dict(),
        )


def verifier_result_from_state(state: RiskInvestigationState) -> dict[str, object]:
    if state.rag_trace is None:
        return {}
    verifier_result = state.rag_trace.get("verifier_result", {})
    if isinstance(verifier_result, dict):
        return verifier_result
    return {}


def confidence_from_terms(
    *,
    overlap_terms: tuple[object, ...],
    missing_terms: tuple[object, ...],
) -> float:
    total_terms = len(overlap_terms) + len(missing_terms)
    if total_terms == 0:
        return 0.0
    return round(len(overlap_terms) / total_terms, 3)


def detect_high_impact_terms(question: str) -> tuple[str, ...]:
    normalized = question.lower()
    return tuple(term for term in HIGH_IMPACT_TERMS if term in normalized)


def deterministic_risk_score(
    *,
    citation_count: int,
    high_impact_term_count: int,
    prompt_injection_detected: bool,
) -> float:
    score = 0.2 + (0.2 * min(citation_count, 3)) + (0.1 * high_impact_term_count)
    if prompt_injection_detected:
        score -= 0.2
    return round(min(max(score, 0.0), 1.0), 3)


def risk_confidence(state: RiskInvestigationState) -> float:
    if state.risk_score is None:
        return 0.0
    confidence = state.risk_score.get("confidence", 0.0)
    return float(confidence)


def risk_feature(state: RiskInvestigationState, feature_name: str) -> float:
    if state.risk_score is None:
        return 0.0
    features = state.risk_score.get("features", {})
    if not isinstance(features, dict):
        return 0.0
    return float(features.get(feature_name, 0.0))
