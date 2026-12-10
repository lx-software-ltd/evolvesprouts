"""Scope grid for staff groups and API keys.

Seed-data assessment (``backend/db/seed/seed_data.sql``):
1. Existing seed SQL still runs. It does not insert these tables or API keys.
2. New NOT NULL columns are filled by this migration's inserts.
3. No renamed or dropped columns. ``api_keys.billing_enabled`` stays.
4. The new tables are seeded here. ``seed_data.sql`` does not repeat them.
5. The ``api_keys.scope`` check adds ``manager`` and ``instructor``. Seed SQL
   does not insert API keys.
6. Foreign keys insert groups, then scopes, then membership. No cycle.

Result: No seed SQL update. ``billing_enabled`` stays populated and unread.

Revision id: ``0094_access_scopes`` (18 chars, <= 32).
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from app.access.catalog import GROUPS, SCOPES, SEED_GRANTS

revision: str = "0094_access_scopes"
down_revision: str | None = "0093_partner_bill_guard"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "access_groups",
        sa.Column("name", sa.Text(), primary_key=True),
        sa.Column("label", sa.Text(), nullable=False),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("editable", sa.Boolean(), nullable=False),
    )
    op.create_table(
        "access_scopes",
        sa.Column("key", sa.Text(), primary_key=True),
        sa.Column("label", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("door", sa.Text(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
    )
    op.create_table(
        "access_group_scopes",
        sa.Column(
            "group_name",
            sa.Text(),
            sa.ForeignKey("access_groups.name", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "scope_key",
            sa.Text(),
            sa.ForeignKey("access_scopes.key", ondelete="CASCADE"),
            primary_key=True,
        ),
    )
    groups = sa.table(
        "access_groups",
        sa.column("name", sa.Text()),
        sa.column("label", sa.Text()),
        sa.column("rank", sa.Integer()),
        sa.column("editable", sa.Boolean()),
    )
    op.bulk_insert(
        groups,
        [
            {"name": name, "label": label, "rank": rank, "editable": editable}
            for name, label, rank, editable in GROUPS
        ],
    )
    scopes = sa.table(
        "access_scopes",
        sa.column("key", sa.Text()),
        sa.column("label", sa.Text()),
        sa.column("description", sa.Text()),
        sa.column("door", sa.Text()),
        sa.column("kind", sa.Text()),
        sa.column("sort_order", sa.Integer()),
    )
    op.bulk_insert(
        scopes,
        [
            {
                "key": scope.key,
                "label": scope.label,
                "description": scope.description,
                "door": scope.door,
                "kind": scope.kind,
                "sort_order": scope.sort_order,
            }
            for scope in SCOPES
        ],
    )
    membership = sa.table(
        "access_group_scopes",
        sa.column("group_name", sa.Text()),
        sa.column("scope_key", sa.Text()),
    )
    op.bulk_insert(
        membership,
        [
            {"group_name": group_name, "scope_key": scope_key}
            for group_name, keys in SEED_GRANTS.items()
            for scope_key in sorted(keys)
        ],
    )
    op.drop_constraint("api_keys_scope_allowed", "api_keys", type_="check")
    op.create_check_constraint(
        "api_keys_scope_allowed",
        "api_keys",
        "scope IN ('admin', 'manager', 'instructor', 'user')",
    )


def downgrade() -> None:
    op.execute(
        "UPDATE api_keys SET scope = 'admin' WHERE scope IN ('manager', 'instructor')"
    )
    op.drop_constraint("api_keys_scope_allowed", "api_keys", type_="check")
    op.create_check_constraint(
        "api_keys_scope_allowed",
        "api_keys",
        "scope IN ('admin', 'user')",
    )
    op.drop_table("access_group_scopes")
    op.drop_table("access_scopes")
    op.drop_table("access_groups")
