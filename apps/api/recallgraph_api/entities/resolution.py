from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

from recallgraph_api.observability.traces import (
    LocalTraceCollector,
    TraceOperation,
    capture_optional_span,
)

LEGAL_SUFFIXES = {
    "co",
    "company",
    "corp",
    "corporation",
    "inc",
    "incorporated",
    "llc",
    "ltd",
    "limited",
    "plc",
}


@dataclass(frozen=True, slots=True)
class EntityAliasCandidate:
    entity_id: str
    canonical_name: str
    aliases: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class EntityResolutionResult:
    raw_name: str
    normalized_name: str
    matched: bool
    entity_id: str | None
    canonical_name: str | None
    matched_alias: str | None
    match_type: str
    score: float

    def as_trace_dict(self) -> dict[str, object]:
        return {
            "normalized_name": self.normalized_name,
            "matched": self.matched,
            "entity_id": self.entity_id,
            "match_type": self.match_type,
            "score": self.score,
        }


def normalize_entity_name(value: str) -> str:
    normalized = value.casefold().replace("&", " and ")
    normalized = re.sub(r"[^a-z0-9]+", " ", normalized)
    tokens = [token for token in normalized.split() if token]
    if len(tokens) >= 3 and tuple(tokens[-3:]) == ("l", "l", "c"):
        tokens = tokens[:-3]
    while tokens and tokens[-1] in LEGAL_SUFFIXES:
        tokens.pop()
    return " ".join(tokens)


def resolve_entity_alias(
    raw_name: str,
    candidates: Iterable[EntityAliasCandidate],
    *,
    threshold: float = 0.85,
    trace_collector: LocalTraceCollector | None = None,
) -> EntityResolutionResult:
    candidate_tuple = tuple(candidates)
    with capture_optional_span(
        trace_collector,
        TraceOperation.ENTITY_RESOLUTION,
        metadata={
            "raw_name": raw_name,
            "candidate_count": len(candidate_tuple),
            "threshold": threshold,
        },
    ) as span:
        result = _resolve_entity_alias(raw_name, candidate_tuple, threshold=threshold)
        if span is not None:
            span.set_metadata(**result.as_trace_dict())
        return result


def _resolve_entity_alias(
    raw_name: str,
    candidates: tuple[EntityAliasCandidate, ...],
    *,
    threshold: float,
) -> EntityResolutionResult:
    normalized_raw = normalize_entity_name(raw_name)
    best_result = EntityResolutionResult(
        raw_name=raw_name,
        normalized_name=normalized_raw,
        matched=False,
        entity_id=None,
        canonical_name=None,
        matched_alias=None,
        match_type="unresolved",
        score=0.0,
    )
    for candidate in candidates:
        names = (candidate.canonical_name, *candidate.aliases)
        for alias in names:
            normalized_alias = normalize_entity_name(alias)
            if normalized_alias == normalized_raw:
                return EntityResolutionResult(
                    raw_name=raw_name,
                    normalized_name=normalized_raw,
                    matched=True,
                    entity_id=candidate.entity_id,
                    canonical_name=candidate.canonical_name,
                    matched_alias=alias,
                    match_type="normalized_alias",
                    score=1.0,
                )

            score = token_similarity(normalized_raw, normalized_alias)
            if score > best_result.score:
                best_result = EntityResolutionResult(
                    raw_name=raw_name,
                    normalized_name=normalized_raw,
                    matched=score >= threshold,
                    entity_id=candidate.entity_id if score >= threshold else None,
                    canonical_name=candidate.canonical_name if score >= threshold else None,
                    matched_alias=alias if score >= threshold else None,
                    match_type="token_similarity" if score >= threshold else "unresolved",
                    score=round(score, 3),
                )
    return best_result


def token_similarity(left: str, right: str) -> float:
    left_tokens = set(left.split())
    right_tokens = set(right.split())
    if not left_tokens or not right_tokens:
        return 0.0
    return len(left_tokens & right_tokens) / len(left_tokens | right_tokens)
