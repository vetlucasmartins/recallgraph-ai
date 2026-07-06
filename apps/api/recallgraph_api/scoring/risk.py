from __future__ import annotations

from dataclasses import dataclass

SOURCE_RELIABILITY_WEIGHTS = {
    "openfda": 0.95,
    "cpsc": 0.9,
    "sec_edgar": 0.9,
    "noaa": 0.75,
    "upload": 0.65,
    "gdelt": 0.55,
}

SEVERITY_TERMS = {
    "battery",
    "burn",
    "death",
    "fire",
    "hazard",
    "injury",
    "legal",
    "overheat",
    "overheating",
    "recall",
    "remediation",
}
NOVELTY_TERMS = {"changed", "change", "new", "novel", "emerging", "recent", "latest"}
VELOCITY_TERMS = {"changed", "this month", "recent", "daily", "increased", "spike", "trend"}
EXPOSURE_TERMS = {
    "supplier",
    "shipments",
    "customers",
    "product",
    "public",
    "quality",
    "recall",
    "distribution",
}


@dataclass(frozen=True, slots=True)
class RiskScoringInput:
    question: str
    citation_count: int
    source_systems: tuple[str, ...]
    evidence_summaries: tuple[str, ...]
    verifier_overlap_terms: tuple[str, ...]
    verifier_missing_terms: tuple[str, ...]
    high_impact_terms: tuple[str, ...]
    prompt_injection_detected: bool

    def __init__(
        self,
        *,
        question: str,
        citation_count: int,
        source_systems: tuple[str, ...] | list[str],
        evidence_summaries: tuple[str, ...] | list[str],
        verifier_overlap_terms: tuple[str, ...] | list[str],
        verifier_missing_terms: tuple[str, ...] | list[str],
        high_impact_terms: tuple[str, ...] | list[str],
        prompt_injection_detected: bool,
    ) -> None:
        object.__setattr__(self, "question", question)
        object.__setattr__(self, "citation_count", citation_count)
        object.__setattr__(self, "source_systems", tuple(source_systems))
        object.__setattr__(self, "evidence_summaries", tuple(evidence_summaries))
        object.__setattr__(self, "verifier_overlap_terms", tuple(verifier_overlap_terms))
        object.__setattr__(self, "verifier_missing_terms", tuple(verifier_missing_terms))
        object.__setattr__(self, "high_impact_terms", tuple(high_impact_terms))
        object.__setattr__(self, "prompt_injection_detected", prompt_injection_detected)


def score_investigation_risk(scoring_input: RiskScoringInput) -> dict[str, object]:
    evidence_text = " ".join((scoring_input.question, *scoring_input.evidence_summaries)).casefold()
    source_reliability = source_reliability_score(scoring_input.source_systems)
    verifier_confidence = confidence_from_terms(
        overlap_terms=scoring_input.verifier_overlap_terms,
        missing_terms=scoring_input.verifier_missing_terms,
    )
    severity = severity_score(evidence_text)
    novelty = novelty_score(evidence_text)
    velocity = velocity_score(evidence_text, scoring_input.citation_count)
    exposure = exposure_score(evidence_text, scoring_input.high_impact_terms)
    confidence = confidence_score(
        verifier_confidence=verifier_confidence,
        source_reliability=source_reliability,
        prompt_injection_detected=scoring_input.prompt_injection_detected,
    )
    score = aggregate_score(
        severity=severity,
        novelty=novelty,
        velocity=velocity,
        exposure=exposure,
        source_reliability=source_reliability,
        confidence=confidence,
        prompt_injection_detected=scoring_input.prompt_injection_detected,
    )
    features = {
        "severity": severity,
        "novelty": novelty,
        "velocity": velocity,
        "exposure": exposure,
        "confidence": confidence,
        "source_reliability": source_reliability,
        "citation_count": scoring_input.citation_count,
        "verifier_overlap_ratio": verifier_confidence,
        "prompt_injection_detected": scoring_input.prompt_injection_detected,
        "high_impact_terms": list(scoring_input.high_impact_terms),
        "source_systems": list(scoring_input.source_systems),
        "decision_support_only": True,
        "feature_notes": {
            "severity": "hazard and impact terms found in cited evidence summaries",
            "novelty": "change-oriented language in the question or evidence",
            "velocity": "citation volume plus recent/trend language",
            "exposure": "supplier/customer/distribution and high-impact terms",
            "source_reliability": "deterministic source-system prior, not a truth guarantee",
        },
    }
    return {
        "score": score,
        "confidence": confidence,
        "features": features,
        "model_name": "deterministic-risk-quality-scorer",
        "model_version": "v2",
    }


def confidence_from_terms(
    *,
    overlap_terms: tuple[object, ...],
    missing_terms: tuple[object, ...],
) -> float:
    total_terms = len(overlap_terms) + len(missing_terms)
    if total_terms == 0:
        return 0.0
    return round(len(overlap_terms) / total_terms, 3)


def source_reliability_score(source_systems: tuple[str, ...]) -> float:
    if not source_systems:
        return 0.5
    weights = [
        SOURCE_RELIABILITY_WEIGHTS.get(source_system, 0.5)
        for source_system in source_systems
    ]
    return round(sum(weights) / len(weights), 3)


def severity_score(evidence_text: str) -> float:
    matched_terms = sum(1 for term in SEVERITY_TERMS if term in evidence_text)
    return round(min(1.0, 0.3 + (0.1 * min(matched_terms, 4))), 3)


def novelty_score(evidence_text: str) -> float:
    matched_terms = sum(1 for term in NOVELTY_TERMS if term in evidence_text)
    if matched_terms:
        return 0.7
    return 0.4


def velocity_score(evidence_text: str, citation_count: int) -> float:
    matched_terms = sum(1 for term in VELOCITY_TERMS if term in evidence_text)
    return round(min(1.0, 0.2 + (0.1 * min(citation_count, 3)) + (0.05 * min(matched_terms, 2))), 3)


def exposure_score(evidence_text: str, high_impact_terms: tuple[str, ...]) -> float:
    matched_terms = sum(1 for term in EXPOSURE_TERMS if term in evidence_text)
    score = 0.2 + (0.125 * min(matched_terms, 3))
    score += 0.125 * min(len(high_impact_terms), 3)
    return round(min(1.0, score), 3)


def confidence_score(
    *,
    verifier_confidence: float,
    source_reliability: float,
    prompt_injection_detected: bool,
) -> float:
    confidence = (0.7 * verifier_confidence) + (0.3 * source_reliability)
    if prompt_injection_detected:
        confidence -= 0.25
    return round(min(max(confidence, 0.0), 1.0), 3)


def aggregate_score(
    *,
    severity: float,
    novelty: float,
    velocity: float,
    exposure: float,
    source_reliability: float,
    confidence: float,
    prompt_injection_detected: bool,
) -> float:
    score = (
        (0.3 * severity)
        + (0.15 * novelty)
        + (0.15 * velocity)
        + (0.2 * exposure)
        + (0.1 * source_reliability)
        + (0.1 * confidence)
    )
    if prompt_injection_detected:
        score -= 0.1
    return round(min(max(score, 0.0), 1.0), 3)
