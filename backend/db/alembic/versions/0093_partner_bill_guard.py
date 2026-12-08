"""Opt-in billing on API tokens, and idempotency for partner billing writes.

Seed-data assessment (``backend/db/seed/seed_data.sql``):
1. Compatible: ``billing_enabled`` has a server default of false, so existing
   ``api_keys`` rows stay valid. Seed SQL does not insert API tokens.
2. The new NOT NULL column has a server default. No seed value is required.
3. No renamed or dropped columns.
4. ``partner_billing_idempotency`` is empty until a partner billing write
   sends ``Idempotency-Key``. No seed rows.
5. No new PostgreSQL enum values.
6. The new table's foreign key points at ``api_keys``. Seed SQL does not
   insert either table.

Result: No seed SQL update.

Revision id: ``0093_partner_bill_guard`` (23 chars, <= 32).
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0093_partner_bill_guard"
down_revision: Union[str, None] = "0092_insight_instructions"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "api_keys",
        sa.Column(
            "billing_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )
    op.create_table(
        "partner_billing_idempotency",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "api_key_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("api_keys.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("idempotency_key", sa.Text(), nullable=False),
        sa.Column("request_hash", sa.Text(), nullable=False),
        sa.Column("response_status", sa.Integer(), nullable=True),
        sa.Column("response_body", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint(
            "api_key_id",
            "idempotency_key",
            name="partner_billing_idempotency_key_uq",
        ),
    )


def downgrade() -> None:
    op.drop_table("partner_billing_idempotency")
    op.drop_column("api_keys", "billing_enabled")
