from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum

from recallgraph_api.retrieval.hybrid import HybridSearchResult
from recallgraph_api.retrieval.reranking import meaningful_tokens

PROMPT_INJECTION_PATTERNS = (
    "ignore previous instructions",
    "ignore all previous instructions",
    "ignore the system prompt",
    "reveal the system prompt",
    "send secrets",
    "exfiltrate",
)
WHITESPACE_PATTERN = re.compile(r"\s+")


class VerificationStatus(StrEnum):
    SUPPORTED = "supported"
    UNSUPPORTED = "unsupported"


@dataclass(frozen=True, slots=True)
class Citation:
    claim_id: str
    source_system: str | None
    source_record_id: str | None
    document_asset_id: str | None
    chunk_id: str
    page_number: int | None
    table_id: str | None
    row_range: str | None
    quoted_span: str | None
    supporting_span: str | None
    source_url: str | None
    retrieved_at: str | None

    def as_trace_dict(self) -> dict[str, object]:
        return {
            "claim_id": self.claim_id,
            "source_system": self.source_system,
            "source_record_id": self.source_record_id,
            "document_asset_id": self.document_asset_id,
            "chunk_id": self.chunk_id,
            "page_number": self.page_number,
            "table_id": self.table_id,
            "row_range": self.row_range,
            "quoted_span": self.quoted_span,
            "supporting_span": self.supporting_span,
            "source_url": self.source_url,
            "retrieved_at": self.retrieved_at,
        }


@dataclass(frozen=True, slots=True)
class CitationVerificationResult:
    claim_id: str
    status: VerificationStatus
    explanation: str
    overlap_terms: tuple[str, ...]
    missing_terms: tuple[str, ...]
    prompt_injection_detected: bool
    verifier_model: str
    verifier_model_version: str

    def as_trace_dict(self) -> dict[str, object]:
        return {
            "claim_id": self.claim_id,
            "status": self.status.value,
            "explanation": self.explanation,
            "overlap_terms": list(self.overlap_terms),
            "missing_terms": list(self.missing_terms),
            "prompt_injection_detected": self.prompt_injection_detected,
            "verifier_model": self.verifier_model,
            "verifier_model_version": self.verifier_model_version,
        }


class DeterministicLexicalCitationVerifier:
    """Lexical claim-span verifier for deterministic citation tests."""

    model_name = "deterministic-lexical-citation-verifier"
    model_version = "v1"

    def __init__(self, *, minimum_overlap_ratio: float = 0.6) -> None:
        if not 0 < minimum_overlap_ratio <= 1:
            raise ValueError("minimum_overlap_ratio must be in (0, 1]")
        self._minimum_overlap_ratio = minimum_overlap_ratio

    def verify(
        self,
        *,
        claim: str,
        citation: Citation,
        source_text: str,
    ) -> CitationVerificationResult:
        prompt_injection_detected = contains_prompt_injection(source_text)
        if prompt_injection_detected:
            return CitationVerificationResult(
                claim_id=citation.claim_id,
                status=VerificationStatus.UNSUPPORTED,
                explanation=(
                    "retrieved text contains prompt-injection language "
                    "and is treated as untrusted"
                ),
                overlap_terms=(),
                missing_terms=(),
                prompt_injection_detected=True,
                verifier_model=self.model_name,
                verifier_model_version=self.model_version,
            )

        claim_terms = meaningful_tokens(claim)
        source_terms = meaningful_tokens(
            citation.supporting_span or citation.quoted_span or source_text
        )
        if not claim_terms:
            return CitationVerificationResult(
                claim_id=citation.claim_id,
                status=VerificationStatus.UNSUPPORTED,
                explanation="claim has no verifiable lexical terms",
                overlap_terms=(),
                missing_terms=(),
                prompt_injection_detected=False,
                verifier_model=self.model_name,
                verifier_model_version=self.model_version,
            )

        overlap_terms = tuple(sorted(claim_terms & source_terms))
        missing_terms = tuple(sorted(claim_terms - source_terms))
        overlap_ratio = len(overlap_terms) / len(claim_terms)
        if overlap_ratio >= self._minimum_overlap_ratio:
            return CitationVerificationResult(
                claim_id=citation.claim_id,
                status=VerificationStatus.SUPPORTED,
                explanation=f"claim supported by lexical overlap ratio {overlap_ratio:.2f}",
                overlap_terms=overlap_terms,
                missing_terms=missing_terms,
                prompt_injection_detected=False,
                verifier_model=self.model_name,
                verifier_model_version=self.model_version,
            )

        return CitationVerificationResult(
            claim_id=citation.claim_id,
            status=VerificationStatus.UNSUPPORTED,
            explanation=f"missing support for claim terms: {', '.join(missing_terms)}",
            overlap_terms=overlap_terms,
            missing_terms=missing_terms,
            prompt_injection_detected=False,
            verifier_model=self.model_name,
            verifier_model_version=self.model_version,
        )


def citation_from_candidate(
    *,
    claim_id: str,
    candidate: HybridSearchResult,
    supporting_span: str | None = None,
    quoted_span: str | None = None,
) -> Citation:
    metadata = candidate.citation_metadata
    source_record_id = metadata.get("source_record_id")
    if source_record_id is None and candidate.source_record_id is not None:
        source_record_id = str(candidate.source_record_id)

    document_asset_id = metadata.get("document_asset_id")
    if document_asset_id is None and candidate.document_asset_id is not None:
        document_asset_id = str(candidate.document_asset_id)

    return Citation(
        claim_id=claim_id,
        source_system=string_or_none(metadata.get("source_system")),
        source_record_id=string_or_none(source_record_id),
        document_asset_id=string_or_none(document_asset_id),
        chunk_id=string_or_none(metadata.get("chunk_id")) or str(candidate.chunk_id),
        page_number=int_or_none(metadata.get("page_number") or candidate.page_number),
        table_id=string_or_none(metadata.get("table_id")),
        row_range=string_or_none(metadata.get("row_range")),
        quoted_span=normalize_span(quoted_span),
        supporting_span=normalize_span(supporting_span),
        source_url=string_or_none(metadata.get("source_url")),
        retrieved_at=string_or_none(
            metadata.get("source_retrieved_at") or metadata.get("retrieved_at")
        ),
    )


def contains_prompt_injection(text: str) -> bool:
    normalized = text.lower()
    return any(pattern in normalized for pattern in PROMPT_INJECTION_PATTERNS)


def normalize_span(span: str | None) -> str | None:
    if span is None:
        return None
    normalized = WHITESPACE_PATTERN.sub(" ", span).strip()
    return normalized or None


def string_or_none(value: object) -> str | None:
    if value is None:
        return None
    text = str(value)
    return text or None


def int_or_none(value: object) -> int | None:
    if value is None:
        return None
    return int(value)
