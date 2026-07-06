"""initial platform schema

Revision ID: 0001_initial_platform_schema
Revises:
Create Date: 2026-07-02 00:00:00.000000
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_platform_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def uuid_pk() -> sa.Column:
    return sa.Column(
        "id",
        postgresql.UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )


def metadata_column() -> sa.Column:
    return sa.Column(
        "metadata",
        postgresql.JSONB(astext_type=sa.Text()),
        nullable=False,
        server_default=sa.text("'{}'::jsonb"),
    )


def created_at_column() -> sa.Column:
    return sa.Column(
        "created_at",
        sa.DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "source_record",
        uuid_pk(),
        sa.Column("source_system", sa.Text(), nullable=False),
        sa.Column("source_record_id", sa.Text(), nullable=False),
        sa.Column("source_url", sa.Text()),
        sa.Column("raw_object_uri", sa.Text()),
        sa.Column("content_hash", sa.Text(), nullable=False),
        sa.Column(
            "retrieved_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("license_or_terms_note", sa.Text()),
        metadata_column(),
        created_at_column(),
        sa.UniqueConstraint(
            "source_system",
            "source_record_id",
            "content_hash",
            name="uq_source_record_identity",
        ),
    )
    op.create_index("ix_source_record_source_system", "source_record", ["source_system"])
    op.create_index("ix_source_record_retrieved_at", "source_record", ["retrieved_at"])

    op.create_table(
        "document_asset",
        uuid_pk(),
        sa.Column("source_record_id", postgresql.UUID(as_uuid=True)),
        sa.Column("storage_uri", sa.Text(), nullable=False),
        sa.Column("content_type", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.Text(), nullable=False),
        sa.Column("file_name", sa.Text()),
        sa.Column("byte_size", sa.BigInteger()),
        sa.Column("status", sa.Text(), nullable=False, server_default="stored"),
        metadata_column(),
        created_at_column(),
        sa.ForeignKeyConstraint(["source_record_id"], ["source_record.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_document_asset_source_record_id", "document_asset", ["source_record_id"])
    op.create_index("ix_document_asset_content_hash", "document_asset", ["content_hash"])

    op.create_table(
        "company",
        uuid_pk(),
        sa.Column("canonical_name", sa.Text(), nullable=False),
        sa.Column("source_system", sa.Text()),
        sa.Column("external_id", sa.Text()),
        metadata_column(),
        created_at_column(),
    )
    op.create_index("ix_company_canonical_name", "company", ["canonical_name"])

    op.create_table(
        "product",
        uuid_pk(),
        sa.Column("company_id", postgresql.UUID(as_uuid=True)),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("product_category", sa.Text()),
        sa.Column("model_number", sa.Text()),
        metadata_column(),
        created_at_column(),
        sa.ForeignKeyConstraint(["company_id"], ["company.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_product_company_id", "product", ["company_id"])
    op.create_index("ix_product_name", "product", ["name"])

    op.create_table(
        "document_chunk",
        uuid_pk(),
        sa.Column("document_asset_id", postgresql.UUID(as_uuid=True)),
        sa.Column("source_record_id", postgresql.UUID(as_uuid=True)),
        sa.Column("chunk_key", sa.Text(), nullable=False),
        sa.Column("text_content", sa.Text(), nullable=False),
        sa.Column("page_number", sa.Integer()),
        sa.Column("table_id", sa.Text()),
        sa.Column("row_range", sa.Text()),
        sa.Column("embedding_model", sa.Text()),
        sa.Column("embedding_model_version", sa.Text()),
        sa.Column("embedding_input_hash", sa.Text()),
        sa.Column("embedding_dim", sa.Integer()),
        metadata_column(),
        created_at_column(),
        sa.ForeignKeyConstraint(["document_asset_id"], ["document_asset.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_record_id"], ["source_record.id"], ondelete="SET NULL"),
        sa.UniqueConstraint("document_asset_id", "chunk_key", name="uq_document_chunk_asset_key"),
    )
    op.execute("ALTER TABLE document_chunk ADD COLUMN embedding vector(1536)")
    op.create_index("ix_document_chunk_document_asset_id", "document_chunk", ["document_asset_id"])
    op.create_index("ix_document_chunk_source_record_id", "document_chunk", ["source_record_id"])

    op.create_table(
        "recall_event",
        uuid_pk(),
        sa.Column("source_record_id", postgresql.UUID(as_uuid=True)),
        sa.Column("company_id", postgresql.UUID(as_uuid=True)),
        sa.Column("product_id", postgresql.UUID(as_uuid=True)),
        sa.Column("event_key", sa.Text(), nullable=False),
        sa.Column("source_system", sa.Text(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("hazard", sa.Text()),
        sa.Column("remedy", sa.Text()),
        sa.Column("event_date", sa.Date()),
        sa.Column("jurisdiction", sa.Text()),
        sa.Column("severity", sa.Text()),
        metadata_column(),
        created_at_column(),
        sa.ForeignKeyConstraint(["source_record_id"], ["source_record.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["company_id"], ["company.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["product_id"], ["product.id"], ondelete="SET NULL"),
        sa.UniqueConstraint("source_system", "event_key", name="uq_recall_event_source_event_key"),
    )
    op.create_index("ix_recall_event_source_record_id", "recall_event", ["source_record_id"])
    op.create_index("ix_recall_event_company_id", "recall_event", ["company_id"])
    op.create_index("ix_recall_event_product_id", "recall_event", ["product_id"])

    op.create_table(
        "entity_mention",
        uuid_pk(),
        sa.Column("source_record_id", postgresql.UUID(as_uuid=True)),
        sa.Column("document_chunk_id", postgresql.UUID(as_uuid=True)),
        sa.Column("entity_type", sa.Text(), nullable=False),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True)),
        sa.Column("canonical_text", sa.Text(), nullable=False),
        sa.Column("raw_text", sa.Text(), nullable=False),
        sa.Column("confidence", sa.Numeric(6, 5)),
        metadata_column(),
        created_at_column(),
        sa.ForeignKeyConstraint(["source_record_id"], ["source_record.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["document_chunk_id"], ["document_chunk.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_entity_mention_source_record_id", "entity_mention", ["source_record_id"])
    op.create_index("ix_entity_mention_document_chunk_id", "entity_mention", ["document_chunk_id"])
    op.create_index("ix_entity_mention_entity_type", "entity_mention", ["entity_type"])

    op.create_table(
        "entity_relationship",
        uuid_pk(),
        sa.Column("subject_type", sa.Text(), nullable=False),
        sa.Column("subject_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("relationship_type", sa.Text(), nullable=False),
        sa.Column("object_type", sa.Text(), nullable=False),
        sa.Column("object_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_record_id", postgresql.UUID(as_uuid=True)),
        sa.Column("confidence", sa.Numeric(6, 5)),
        metadata_column(),
        created_at_column(),
        sa.ForeignKeyConstraint(["source_record_id"], ["source_record.id"], ondelete="SET NULL"),
    )
    op.create_index(
        "ix_entity_relationship_subject",
        "entity_relationship",
        ["subject_type", "subject_id"],
    )
    op.create_index(
        "ix_entity_relationship_object",
        "entity_relationship",
        ["object_type", "object_id"],
    )
    op.create_index(
        "ix_entity_relationship_type",
        "entity_relationship",
        ["relationship_type"],
    )

    op.create_table(
        "risk_signal",
        uuid_pk(),
        sa.Column("source_record_id", postgresql.UUID(as_uuid=True)),
        sa.Column("entity_type", sa.Text(), nullable=False),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("signal_type", sa.Text(), nullable=False),
        sa.Column("severity", sa.Numeric(6, 5)),
        sa.Column("confidence", sa.Numeric(6, 5)),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        metadata_column(),
        created_at_column(),
        sa.ForeignKeyConstraint(["source_record_id"], ["source_record.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_risk_signal_entity", "risk_signal", ["entity_type", "entity_id"])
    op.create_index("ix_risk_signal_observed_at", "risk_signal", ["observed_at"])

    op.create_table(
        "risk_score_snapshot",
        uuid_pk(),
        sa.Column("entity_type", sa.Text(), nullable=False),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("score", sa.Numeric(8, 5), nullable=False),
        sa.Column("confidence", sa.Numeric(6, 5), nullable=False),
        sa.Column(
            "computed_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "feature_breakdown",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        metadata_column(),
    )
    op.create_index("ix_risk_score_snapshot_entity", "risk_score_snapshot", ["entity_type", "entity_id"])
    op.create_index("ix_risk_score_snapshot_computed_at", "risk_score_snapshot", ["computed_at"])

    op.create_table(
        "agent_run",
        uuid_pk(),
        sa.Column("workflow_name", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column(
            "input_payload",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "output_payload",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("trace_id", sa.Text()),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        metadata_column(),
    )
    op.create_index("ix_agent_run_workflow_status", "agent_run", ["workflow_name", "status"])
    op.create_index("ix_agent_run_started_at", "agent_run", ["started_at"])

    op.create_table(
        "eval_result",
        uuid_pk(),
        sa.Column("eval_run_id", sa.Text(), nullable=False),
        sa.Column("git_sha", sa.Text()),
        sa.Column("dataset_version", sa.Text(), nullable=False),
        sa.Column("prompt_version", sa.Text()),
        sa.Column("model_version", sa.Text()),
        sa.Column("retriever_version", sa.Text()),
        sa.Column("metric_name", sa.Text(), nullable=False),
        sa.Column("metric_value", sa.Numeric(12, 6), nullable=False),
        sa.Column("pass_fail", sa.Boolean(), nullable=False),
        sa.Column("trace_url", sa.Text()),
        metadata_column(),
        created_at_column(),
    )
    op.create_index("ix_eval_result_eval_run_id", "eval_result", ["eval_run_id"])
    op.create_index("ix_eval_result_metric_name", "eval_result", ["metric_name"])


def downgrade() -> None:
    op.drop_table("eval_result")
    op.drop_table("agent_run")
    op.drop_table("risk_score_snapshot")
    op.drop_table("risk_signal")
    op.drop_table("entity_relationship")
    op.drop_table("entity_mention")
    op.drop_table("recall_event")
    op.drop_table("document_chunk")
    op.drop_table("product")
    op.drop_table("company")
    op.drop_table("document_asset")
    op.drop_table("source_record")
    op.execute("DROP EXTENSION IF EXISTS vector")
