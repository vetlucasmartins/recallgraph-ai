import json
from pathlib import Path

from recallgraph_api.entities.resolution import (
    EntityAliasCandidate,
    normalize_entity_name,
    resolve_entity_alias,
)
from recallgraph_api.observability.traces import LocalTraceCollector

FIXTURE_PATH = (
    Path(__file__).resolve().parents[4]
    / "packages"
    / "evals"
    / "fixtures"
    / "entity_resolution.v1.jsonl"
)


def test_normalize_entity_name_handles_punctuation_casing_and_legal_suffixes() -> None:
    assert normalize_entity_name("  ACME Medical Devices, L.L.C. ") == "acme medical devices"
    assert normalize_entity_name("Beta-Battery Corporation") == "beta battery"
    assert normalize_entity_name("Contoso Mobility Co.") == "contoso mobility"


def test_resolve_entity_alias_matches_aliases_without_collapsing_distinct_entities() -> None:
    candidates = (
        EntityAliasCandidate(
            entity_id="company-acme-devices",
            canonical_name="Acme Medical Devices LLC",
            aliases=("ACME Medical Devices", "Acme Devices"),
        ),
        EntityAliasCandidate(
            entity_id="company-acme-repair",
            canonical_name="Acme Medical Device Repair LLC",
            aliases=("Acme Repair",),
        ),
    )
    collector = LocalTraceCollector(trace_id="trace-entity")

    exact = resolve_entity_alias(
        "acme medical devices, llc",
        candidates,
        trace_collector=collector,
    )
    distinct = resolve_entity_alias("Acme Medical Device Repair", candidates)

    assert exact.matched is True
    assert exact.entity_id == "company-acme-devices"
    assert exact.match_type == "normalized_alias"
    assert distinct.matched is True
    assert distinct.entity_id == "company-acme-repair"
    assert distinct.entity_id != exact.entity_id
    assert "entity_resolution.resolve" in collector.as_summary()["operations"]


def test_entity_resolution_eval_fixture_cases_are_measured() -> None:
    candidates = (
        EntityAliasCandidate(
            entity_id="company-acme-devices",
            canonical_name="Acme Medical Devices LLC",
            aliases=("ACME Medical Devices", "Acme Devices"),
        ),
        EntityAliasCandidate(
            entity_id="company-acme-repair",
            canonical_name="Acme Medical Device Repair LLC",
            aliases=("Acme Repair",),
        ),
        EntityAliasCandidate(
            entity_id="company-beta-battery",
            canonical_name="Beta Battery Corporation",
            aliases=("Beta-Battery Corp.",),
        ),
    )

    rows = [json.loads(line) for line in FIXTURE_PATH.read_text().splitlines() if line.strip()]

    assert rows
    for row in rows:
        result = resolve_entity_alias(row["raw_name"], candidates)
        assert result.entity_id == row["expected_entity_id"]
        assert result.matched is row["expected_match"]
        assert result.score >= row["min_score"]
