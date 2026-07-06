"""document chunk retrieval indexes

Revision ID: 0002_retrieval_indexes
Revises: 0001_initial_platform_schema
Create Date: 2026-07-02 00:00:00.000000
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0002_retrieval_indexes"
down_revision: str | None = "0001_initial_platform_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_document_chunk_embedding_hnsw
        ON document_chunk USING hnsw (embedding vector_cosine_ops)
        WHERE embedding IS NOT NULL
        """
    )
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_document_chunk_text_content_fts
        ON document_chunk USING gin (to_tsvector('english', coalesce(text_content, '')))
        """
    )


def downgrade() -> None:
    op.drop_index("ix_document_chunk_text_content_fts", table_name="document_chunk")
    op.drop_index("ix_document_chunk_embedding_hnsw", table_name="document_chunk")
