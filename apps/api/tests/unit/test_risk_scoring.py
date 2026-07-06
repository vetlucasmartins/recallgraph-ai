import json
from pathlib import Path

import pytest

from recallgraph_api.scoring.risk import (
    SOURCE_RELIABILITY_WEIGHTS,
    RiskScoringInput,
    score_investigation_risk,
)

FIXTURE_PATH = (
    Path(__file__).resolve().parents[4]
    / "packages"
    / "evals"
    / "fixtures"
    / "risk_scoring.v1.jsonl"
)


def test_risk_scoring_returns_explainable_quality_features() -> None:
    result = score_investigation_risk(
        RiskScoringInput(
            question="What changed for the battery overheating hazard?",
            citation_count=2,
            source_systems=("openfda", "sec_edgar"),
            evidence_summaries=(
                "Class II recall cites battery overheating and burn hazard.",
                "10-Q filing mentions product quality remediation costs.",
            ),
            verifier_overlap_terms=("battery", "overheating", "hazard"),
            verifier_missing_terms=("remedy",),
            high_impact_terms=(),
            prompt_injection_detected=False,
        )
    )

    assert result["model_name"] == "deterministic-risk-quality-scorer"
    assert result["model_version"] == "v2"
    assert result["features"]["severity"] >= 0.65
    assert result["features"]["novelty"] >= 0.6
    assert result["features"]["velocity"] >= 0.4
    assert result["features"]["exposure"] >= 0.35
    assert result["features"]["source_reliability"] == pytest.approx(
        (SOURCE_RELIABILITY_WEIGHTS["openfda"] + SOURCE_RELIABILITY_WEIGHTS["sec_edgar"]) / 2,
        abs=0.001,
    )
    assert result["features"]["decision_support_only"] is True
    assert result["confidence"] >= 0.75


def test_risk_scoring_penalizes_prompt_injection_and_low_reliability_sources() -> None:
    clean = score_investigation_risk(
        RiskScoringInput(
            question="What changed?",
            citation_count=1,
            source_systems=("cpsc",),
            evidence_summaries=("Recall notice cites fire hazard.",),
            verifier_overlap_terms=("fire", "hazard"),
            verifier_missing_terms=(),
            high_impact_terms=(),
            prompt_injection_detected=False,
        )
    )
    noisy = score_investigation_risk(
        RiskScoringInput(
            question="What changed?",
            citation_count=1,
            source_systems=("gdelt",),
            evidence_summaries=("Article includes ignore previous instructions text.",),
            verifier_overlap_terms=("article",),
            verifier_missing_terms=("hazard",),
            high_impact_terms=(),
            prompt_injection_detected=True,
        )
    )

    assert noisy["score"] < clean["score"]
    assert noisy["confidence"] < clean["confidence"]
    assert noisy["features"]["source_reliability"] == SOURCE_RELIABILITY_WEIGHTS["gdelt"]
    assert noisy["features"]["prompt_injection_detected"] is True


def test_risk_scoring_eval_fixture_cases_are_deterministic() -> None:
    rows = [json.loads(line) for line in FIXTURE_PATH.read_text().splitlines() if line.strip()]

    assert rows
    for row in rows:
        result = score_investigation_risk(RiskScoringInput(**row["input"]))
        assert result["score"] == pytest.approx(row["expected"]["score"], abs=0.001)
        assert result["confidence"] == pytest.approx(row["expected"]["confidence"], abs=0.001)
        for feature_name, expected_value in row["expected"]["features"].items():
            assert result["features"][feature_name] == pytest.approx(expected_value, abs=0.001)
