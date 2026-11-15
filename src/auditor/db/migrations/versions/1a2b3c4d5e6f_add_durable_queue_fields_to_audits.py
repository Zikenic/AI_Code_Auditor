"""add durable queue fields to audits

Revision ID: 1a2b3c4d5e6f
Revises: 0c5dbcd1df7e
Create Date: 2026-11-13 15:54:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "1a2b3c4d5e6f"
down_revision: str | Sequence[str] | None = "0c5dbcd1df7e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add durable queue lease, worker ownership, claim token, and retry columns to audits table."""
    op.add_column("audits", sa.Column("locked_at", sa.DateTime(), nullable=True))
    op.add_column("audits", sa.Column("locked_by", sa.String(length=64), nullable=True))
    op.add_column("audits", sa.Column("claim_token", sa.String(length=64), nullable=True))
    op.add_column("audits", sa.Column("retry_count", sa.Integer(), server_default="0", nullable=False))
    op.add_column("audits", sa.Column("max_retries", sa.Integer(), server_default="3", nullable=False))
    op.add_column("audits", sa.Column("last_heartbeat_at", sa.DateTime(), nullable=True))
    op.create_index(op.f("ix_audits_locked_at"), "audits", ["locked_at"], unique=False)
    op.create_index(op.f("ix_audits_claim_token"), "audits", ["claim_token"], unique=False)


def downgrade() -> None:
    """Remove durable queue columns from audits table."""
    op.drop_index(op.f("ix_audits_claim_token"), table_name="audits")
    op.drop_index(op.f("ix_audits_locked_at"), table_name="audits")
    op.drop_column("audits", "last_heartbeat_at")
    op.drop_column("audits", "max_retries")
    op.drop_column("audits", "retry_count")
    op.drop_column("audits", "claim_token")
    op.drop_column("audits", "locked_by")
    op.drop_column("audits", "locked_at")
