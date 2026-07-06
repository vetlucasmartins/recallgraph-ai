from __future__ import annotations

import re
from dataclasses import dataclass
from uuid import UUID

from recallgraph_api.retrieval.hybrid import HybridSearchResult

TOKEN_PATTERN = re.compile(r"[a-z0-9]+")
STOP_WORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "for",
    "from",
    "in",
    "is",
    "of",
    "on",
    "or",
    "the",
    "to",
    "was",
    "were",
    "what",
    "why",
}


@dataclass(frozen=True, slots=True)
class RerankedResult:
    candidate: HybridSearchResult
    rank: int
    score: float
    reason: str
    features: dict[str, float]
    model_name: str
    model_version: str

    @property
    def chunk_id(self) -> UUID:
        return self.candidate.chunk_id

    @property
    def text_content(self) -> str:
        return self.candidate.text_content


class DeterministicReranker:
    """Local reranker boundary that exposes deterministic features for tests."""

    model_name = "deterministic-local-reranker"
    model_version = "v1"

    def rerank(
        self,
        *,
        query: str,
        candidates: list[HybridSearchResult],
        top_k: int,
    ) -> list[RerankedResult]:
        if top_k <= 0:
            raise ValueError("top_k must be positive")

        scored = [
            self._score_candidate(query=query, candidate=candidate) for candidate in candidates
        ]
        scored.sort(
            key=lambda result: (
                -result.score,
                -result.candidate.hybrid_score,
                str(result.chunk_id),
            )
        )
        return [
            RerankedResult(
                candidate=result.candidate,
                rank=rank,
                score=result.score,
                reason=result.reason,
                features=result.features,
                model_name=result.model_name,
                model_version=result.model_version,
            )
            for rank, result in enumerate(scored[:top_k], start=1)
        ]

    def _score_candidate(self, *, query: str, candidate: HybridSearchResult) -> RerankedResult:
        query_tokens = meaningful_tokens(query)
        candidate_tokens = meaningful_tokens(candidate.text_content)
        overlap_terms = query_tokens & candidate_tokens
        query_token_overlap = len(overlap_terms) / len(query_tokens) if query_tokens else 0.0
        citation_lineage = citation_lineage_score(candidate)
        score = round(
            (0.6 * query_token_overlap)
            + (0.3 * candidate.hybrid_score)
            + (0.1 * citation_lineage),
            6,
        )
        features = {
            "query_token_overlap": round(query_token_overlap, 6),
            "hybrid_score": candidate.hybrid_score,
            "citation_lineage": citation_lineage,
        }
        reason = (
            f"token_overlap={features['query_token_overlap']}; "
            f"hybrid_score={candidate.hybrid_score}; "
            f"citation_lineage={citation_lineage}"
        )
        return RerankedResult(
            candidate=candidate,
            rank=0,
            score=score,
            reason=reason,
            features=features,
            model_name=self.model_name,
            model_version=self.model_version,
        )


def meaningful_tokens(text: str) -> set[str]:
    return {token for token in TOKEN_PATTERN.findall(text.lower()) if token not in STOP_WORDS}


def citation_lineage_score(candidate: HybridSearchResult) -> float:
    metadata = candidate.citation_metadata
    required = [
        metadata.get("source_system"),
        metadata.get("source_record_id") or candidate.source_record_id,
        metadata.get("chunk_id") or candidate.chunk_id,
    ]
    return 1.0 if all(required) else 0.0
