from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class ModelCapability(StrEnum):
    EMBEDDING = "embedding"
    RERANKING = "reranking"
    CITATION_VERIFIER = "citation_verifier"
    RISK_SCORING = "risk_scoring"
    FUTURE_PROVIDER_ADAPTER = "future_provider_adapter"


@dataclass(frozen=True, slots=True)
class ModelRegistryEntry:
    model_id: str
    capability: ModelCapability
    provider: str
    model_name: str
    model_version: str
    deterministic: bool
    local_only: bool
    fallback_model_ids: tuple[str, ...] = ()
    notes: str = ""

    def as_trace_dict(self) -> dict[str, object]:
        return {
            "model_id": self.model_id,
            "capability": self.capability.value,
            "provider": self.provider,
            "model_name": self.model_name,
            "model_version": self.model_version,
            "deterministic": self.deterministic,
            "local_only": self.local_only,
            "fallback_model_ids": list(self.fallback_model_ids),
        }


LOCAL_MODEL_REGISTRY: tuple[ModelRegistryEntry, ...] = (
    ModelRegistryEntry(
        model_id="deterministic-local-hash-embedding",
        capability=ModelCapability.EMBEDDING,
        provider="local",
        model_name="deterministic-local-hash-embedding",
        model_version="v1",
        deterministic=True,
        local_only=True,
        notes="Lexical hashing adapter used for local embeddings and tests.",
    ),
    ModelRegistryEntry(
        model_id="deterministic-local-reranker",
        capability=ModelCapability.RERANKING,
        provider="local",
        model_name="deterministic-local-reranker",
        model_version="v1",
        deterministic=True,
        local_only=True,
        notes="Lexical overlap reranker boundary for Step 5 and Step 8 smoke tests.",
    ),
    ModelRegistryEntry(
        model_id="deterministic-lexical-citation-verifier",
        capability=ModelCapability.CITATION_VERIFIER,
        provider="local",
        model_name="deterministic-lexical-citation-verifier",
        model_version="v1",
        deterministic=True,
        local_only=True,
        notes="Claim/span verifier that rejects prompt-injection-tainted retrieved text.",
    ),
    ModelRegistryEntry(
        model_id="deterministic-risk-quality-scorer",
        capability=ModelCapability.RISK_SCORING,
        provider="local",
        model_name="deterministic-risk-quality-scorer",
        model_version="v2",
        deterministic=True,
        local_only=True,
        notes=(
            "Explainable deterministic risk scoring for severity, novelty, velocity, "
            "exposure, confidence, and source reliability."
        ),
    ),
    ModelRegistryEntry(
        model_id="future-provider-adapter",
        capability=ModelCapability.FUTURE_PROVIDER_ADAPTER,
        provider="local",
        model_name="future-provider-adapter",
        model_version="unconfigured",
        deterministic=True,
        local_only=True,
        notes="Registry placeholder for hosted model adapters; no keys or env values are stored.",
    ),
)


def list_model_registry() -> tuple[ModelRegistryEntry, ...]:
    return LOCAL_MODEL_REGISTRY


def get_model_entry(model_id: str) -> ModelRegistryEntry:
    for entry in LOCAL_MODEL_REGISTRY:
        if entry.model_id == model_id:
            return entry
    raise KeyError(f"unknown model registry entry: {model_id}")


def model_versions_for_trace() -> dict[str, str]:
    return {
        entry.model_id: entry.model_version
        for entry in LOCAL_MODEL_REGISTRY
        if entry.capability != ModelCapability.FUTURE_PROVIDER_ADAPTER
    }
