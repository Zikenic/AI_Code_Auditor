"""add week10 mvp fields

Revision ID: 2b3c4d5e6f7a
Revises: 1a2b3c4d5e6f
Create Date: 2026-11-30 17:25:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "2b3c4d5e6f7a"
down_revision: str | Sequence[str] | None = "1a2b3c4d5e6f"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add repository config, audit cache/superseding, and finding feedback columns."""
    op.add_column(
        "repositories",
        sa.Column("default_configuration", sa.String(length=10), server_default="A", nullable=False),
    )
    op.add_column(
        "repositories",
        sa.Column("config", sa.JSON(), server_default="{}", nullable=False),
    )

    op.add_column("audits", sa.Column("superseded_by_audit_id", sa.String(length=36), nullable=True))
    op.add_column("audits", sa.Column("cache_hit_from_audit_id", sa.String(length=36), nullable=True))
    op.create_index(
        op.f("ix_audits_superseded_by_audit_id"),
        "audits",
        ["superseded_by_audit_id"],
        unique=False,
    )

    op.add_column(
        "findings",
        sa.Column("verification_status", sa.String(length=24), server_default="unverified", nullable=False),
    )
    op.add_column("findings", sa.Column("feedback_note", sa.Text(), nullable=True))
    op.add_column("findings", sa.Column("feedback_by", sa.String(length=128), nullable=True))
    op.add_column("findings", sa.Column("feedback_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    """Remove repository config, audit cache/superseding, and finding feedback columns."""
    op.drop_column("findings", "feedback_at")
    op.drop_column("findings", "feedback_by")
    op.drop_column("findings", "feedback_note")
    op.drop_column("findings", "verification_status")

    op.drop_index(op.f("ix_audits_superseded_by_audit_id"), table_name="audits")
    op.drop_column("audits", "cache_hit_from_audit_id")
    op.drop_column("audits", "superseded_by_audit_id")

    op.drop_column("repositories", "config")
    op.drop_column("repositories", "default_configuration")
