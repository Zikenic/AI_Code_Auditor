"""add batch reviews table and audits.batch_id

Revision ID: 3c4d5e6f7a8b
Revises: 2b3c4d5e6f7a
Create Date: 2026-12-25 00:10:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "3c4d5e6f7a8b"
down_revision: str | Sequence[str] | None = "2b3c4d5e6f7a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create audit_batches table and link audits.batch_id."""
    op.create_table(
        "audit_batches",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("repository_id", sa.String(length=36), nullable=False),
        sa.Column("configuration", sa.String(length=10), server_default="A", nullable=False),
        sa.Column("status", sa.String(length=20), server_default="pending", nullable=False),
        sa.Column("max_concurrency", sa.Integer(), server_default="2", nullable=False),
        sa.Column("budget_limit_usd", sa.Float(), nullable=True),
        sa.Column("per_audit_budget_usd", sa.Float(), nullable=True),
        sa.Column("estimated_cost_usd", sa.Float(), server_default="0", nullable=False),
        sa.Column("actual_cost_usd", sa.Float(), server_default="0", nullable=False),
        sa.Column("total_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("publish_github_comments", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("force_rescan", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("skipped_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("metadata_json", sa.JSON(), server_default="{}", nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["repository_id"], ["repositories.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_audit_batches_repository_id"), "audit_batches", ["repository_id"], unique=False)
    op.create_index(op.f("ix_audit_batches_status"), "audit_batches", ["status"], unique=False)

    with op.batch_alter_table("audits") as batch_op:
        batch_op.add_column(sa.Column("batch_id", sa.String(length=36), nullable=True))
        batch_op.create_index(op.f("ix_audits_batch_id"), ["batch_id"], unique=False)
        batch_op.create_foreign_key("fk_audits_batch_id_audit_batches", "audit_batches", ["batch_id"], ["id"])


def downgrade() -> None:
    """Drop audits.batch_id and audit_batches table."""
    with op.batch_alter_table("audits") as batch_op:
        batch_op.drop_constraint("fk_audits_batch_id_audit_batches", type_="foreignkey")
        batch_op.drop_index(op.f("ix_audits_batch_id"))
        batch_op.drop_column("batch_id")

    op.drop_index(op.f("ix_audit_batches_status"), table_name="audit_batches")
    op.drop_index(op.f("ix_audit_batches_repository_id"), table_name="audit_batches")
    op.drop_table("audit_batches")
