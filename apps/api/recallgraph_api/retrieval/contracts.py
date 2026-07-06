from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from recallgraph_api.retrieval.embeddings import EmbeddingResult


@dataclass(frozen=True, slots=True)
class RetrievalFilters:
    source_systems: tuple[str, ...] = ()
    source_record_ids: tuple[UUID, ...] = ()
    document_asset_ids: tuple[UUID, ...] = ()

    def as_trace_dict(self) -> dict[str, list[str]]:
        trace: dict[str, list[str]] = {}
        if self.source_systems:
            trace["source_systems"] = list(self.source_systems)
        if self.source_record_ids:
            trace["source_record_ids"] = [str(source_id) for source_id in self.source_record_ids]
        if self.document_asset_ids:
            trace["document_asset_ids"] = [
                str(document_id) for document_id in self.document_asset_ids
            ]
        return trace


class EmbeddingAdapter(Protocol):
    model_name: str
    model_version: str
    dimension: int

    def embed(self, text: str) -> EmbeddingResult:
        """Return a versioned embedding result for untrusted input text."""
