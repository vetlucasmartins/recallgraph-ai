from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import bindparam, text
from sqlalchemy.ext.asyncio import AsyncSession

from recallgraph_api.retrieval.contracts import EmbeddingAdapter
from recallgraph_api.retrieval.embeddings import EmbeddingStatus


@dataclass(frozen=True, slots=True)
class EmbeddingPersistenceResult:
    chunks_seen: int
    embedded_count: int
    skipped_count: int
    failed_count: int
    errors: tuple[str, ...] = ()


class DocumentChunkEmbeddingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def embed_document_chunks(
        self,
        *,
        adapter: EmbeddingAdapter,
        chunk_ids: tuple[UUID, ...] = (),
    ) -> EmbeddingPersistenceResult:
        rows = await self._load_embedding_candidates(chunk_ids=chunk_ids)
        embedded_count = 0
        skipped_count = 0
        errors: list[str] = []

        for row in rows:
            embedding = adapter.embed(row["text_content"])
            if embedding.status != EmbeddingStatus.SUCCESS:
                errors.append(f"{row['id']}: {embedding.error or 'embedding_failed'}")
                continue

            unchanged = (
                row["has_embedding"]
                and row["embedding_model"] == embedding.model_name
                and row["embedding_model_version"] == embedding.model_version
                and row["embedding_input_hash"] == embedding.input_hash
                and row["embedding_dim"] == embedding.embedding_dim
            )
            if unchanged:
                skipped_count += 1
                continue

            await self._persist_embedding(
                chunk_id=row["id"],
                vector=embedding.vector,
                model_name=embedding.model_name,
                model_version=embedding.model_version,
                input_hash=embedding.input_hash,
                embedding_dim=embedding.embedding_dim,
            )
            embedded_count += 1

        await self._session.flush()
        return EmbeddingPersistenceResult(
            chunks_seen=len(rows),
            embedded_count=embedded_count,
            skipped_count=skipped_count,
            failed_count=len(errors),
            errors=tuple(errors),
        )

    async def _load_embedding_candidates(
        self,
        *,
        chunk_ids: tuple[UUID, ...],
    ) -> list[dict[str, Any]]:
        sql = """
            SELECT
                id,
                text_content,
                embedding IS NOT NULL AS has_embedding,
                embedding_model,
                embedding_model_version,
                embedding_input_hash,
                embedding_dim
            FROM document_chunk
        """
        parameters: dict[str, object] = {}
        statement = text(sql)

        if chunk_ids:
            statement = text(f"{sql} WHERE id IN :chunk_ids").bindparams(
                bindparam("chunk_ids", expanding=True)
            )
            parameters["chunk_ids"] = chunk_ids

        result = await self._session.execute(statement, parameters)
        return [dict(row) for row in result.mappings().all()]

    async def _persist_embedding(
        self,
        *,
        chunk_id: UUID,
        vector: tuple[float, ...],
        model_name: str,
        model_version: str,
        input_hash: str,
        embedding_dim: int,
    ) -> None:
        await self._session.execute(
            text(
                """
                UPDATE document_chunk
                SET
                    embedding = CAST(:embedding AS vector),
                    embedding_model = :embedding_model,
                    embedding_model_version = :embedding_model_version,
                    embedding_input_hash = :embedding_input_hash,
                    embedding_dim = :embedding_dim
                WHERE id = :chunk_id
                """
            ),
            {
                "chunk_id": chunk_id,
                "embedding": vector_to_pgvector_literal(vector),
                "embedding_model": model_name,
                "embedding_model_version": model_version,
                "embedding_input_hash": input_hash,
                "embedding_dim": embedding_dim,
            },
        )


def vector_to_pgvector_literal(vector: tuple[float, ...]) -> str:
    return "[" + ",".join(f"{value:.8f}" for value in vector) + "]"
