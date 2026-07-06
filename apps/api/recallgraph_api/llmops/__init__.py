"""Prompt and model registry boundaries for deterministic LLMOps scaffolding."""

from recallgraph_api.llmops.model_registry import (
    ModelCapability,
    ModelRegistryEntry,
    get_model_entry,
    list_model_registry,
    model_versions_for_trace,
)

__all__ = [
    "ModelCapability",
    "ModelRegistryEntry",
    "get_model_entry",
    "list_model_registry",
    "model_versions_for_trace",
]
