"""Scope grid for staff groups and API keys.

The catalogue is copied here as literals. This file does not import
``app``. Replaying history stays the same when the code changes.
Downgrade maps manager and instructor keys to user, which narrows
access. It does not promote them to admin.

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

revision: str = "0094_access_scopes"
down_revision: str | None = "0093_partner_bill_guard"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_GROUPS = (
    ("admin", "Admin", 1, False),
    ("manager", "Manager", 2, True),
    ("instructor", "Instructor", 3, True),
    ("user", "User", 4, True),
)

_SCOPES = (
    ("console", "Console", "Open the staff app.", "staff", "flag", 10),
    ("audit_log.view", "Audit log", "Read audit history.", "staff", "view", 20),
    (
        "files.view",
        "Files",
        "View files on the staff Assets screen and granted files.",
        "staff",
        "view",
        30,
    ),
    ("files.edit", "Files", "Change non-guide files.", "staff", "edit", 31),
    (
        "files.all",
        "All files",
        "Skip the grant check on /v1/user/assets.",
        "staff",
        "flag",
        32,
    ),
    ("guides.view", "Guides", "View website guides.", "both", "view", 40),
    ("guides.edit", "Guides", "Add, publish, and delete guides.", "both", "edit", 41),
    (
        "contacts.view",
        "Contacts",
        "View contacts, search, and the map.",
        "both",
        "view",
        50,
    ),
    ("contacts.edit", "Contacts", "Change and merge contacts.", "both", "edit", 51),
    ("notes.view", "Notes", "View notes on a contact.", "both", "view", 60),
    ("notes.edit", "Notes", "Change notes on a contact.", "both", "edit", 61),
    ("families.view", "Families", "View families and members.", "both", "view", 70),
    ("families.edit", "Families", "Change families and members.", "both", "edit", 71),
    (
        "organisations.view",
        "Organisations",
        "View organisations that are not vendors or partners.",
        "both",
        "view",
        80,
    ),
    (
        "organisations.edit",
        "Organisations",
        "Change those organisations.",
        "both",
        "edit",
        81,
    ),
    ("mailchimp.view", "Mailchimp", "View sync status.", "staff", "view", 90),
    ("mailchimp.edit", "Mailchimp", "Start a sync.", "staff", "edit", 91),
    ("vendors.view", "Vendors", "View vendor organisations.", "both", "view", 100),
    ("vendors.edit", "Vendors", "Change vendor organisations.", "both", "edit", 101),
    (
        "partners.view",
        "Partners",
        "View partner organisations on Services → Partners.",
        "both",
        "view",
        110,
    ),
    ("partners.edit", "Partners", "Change partner organisations.", "both", "edit", 111),
    ("venues.view", "Venues", "View locations.", "both", "view", 120),
    ("venues.edit", "Venues", "Change locations.", "both", "edit", 121),
    ("areas.view", "Areas", "View geographic areas.", "both", "view", 130),
    ("areas.edit", "Areas", "Change geographic areas.", "both", "edit", 131),
    ("whatsapp.view", "WhatsApp", "View WhatsApp conversations.", "both", "view", 140),
    (
        "whatsapp.import",
        "WhatsApp import",
        "Import a WhatsApp export.",
        "staff",
        "flag",
        141,
    ),
    (
        "messenger.view",
        "Messenger",
        "View Messenger conversations.",
        "both",
        "view",
        150,
    ),
    (
        "instagram.view",
        "Instagram",
        "View Instagram conversations.",
        "both",
        "view",
        160,
    ),
    (
        "inbox.import",
        "Inbox import",
        "Backfill Messenger and Instagram.",
        "staff",
        "flag",
        161,
    ),
    ("services.view", "Service catalogue", "View services.", "both", "view", 170),
    ("services.edit", "Service catalogue", "Change services.", "both", "edit", 171),
    ("instances.view", "Instances", "View scheduled instances.", "both", "view", 180),
    ("instances.edit", "Instances", "Change scheduled instances.", "both", "edit", 181),
    ("enrollments.view", "Enrollments", "View enrollments.", "staff", "view", 190),
    ("enrollments.edit", "Enrollments", "Change enrollments.", "staff", "edit", 191),
    (
        "discount_codes.view",
        "Discount codes",
        "View discount codes.",
        "staff",
        "view",
        200,
    ),
    (
        "discount_codes.edit",
        "Discount codes",
        "Change discount codes.",
        "staff",
        "edit",
        201,
    ),
    (
        "certificates.view",
        "Certificates",
        "View completion certificates.",
        "staff",
        "view",
        210,
    ),
    (
        "certificates.edit",
        "Certificates",
        "Change completion certificates.",
        "staff",
        "edit",
        211,
    ),
    ("calendar.view", "Calendar", "View manual blocks.", "staff", "view", 220),
    ("calendar.edit", "Calendar", "Change manual blocks.", "staff", "edit", 221),
    ("leads.view", "Leads", "View the sales pipeline.", "staff", "view", 230),
    ("leads.edit", "Leads", "Change leads.", "staff", "edit", 231),
    ("daily_plan.view", "Daily plan", "View the daily plan.", "staff", "view", 240),
    ("daily_plan.edit", "Daily plan", "Change the daily plan.", "staff", "edit", 241),
    (
        "sales_analytics.view",
        "Sales analytics",
        "View lead analytics.",
        "staff",
        "view",
        250,
    ),
    (
        "sales_settings.view",
        "Sales settings",
        "View lead settings.",
        "staff",
        "view",
        260,
    ),
    (
        "sales_settings.edit",
        "Sales settings",
        "Change lead settings.",
        "staff",
        "edit",
        261,
    ),
    (
        "invoices.view",
        "Client invoices",
        "View invoices and export.",
        "both",
        "view",
        270,
    ),
    (
        "invoices.edit",
        "Client invoices",
        "Draft, issue, void, and email invoices.",
        "both",
        "edit",
        271,
    ),
    ("payments.view", "Payments", "View payments.", "both", "view", 280),
    (
        "payments.edit",
        "Payments",
        "Record, confirm, refund, and delete payments.",
        "both",
        "edit",
        281,
    ),
    ("allocations.view", "Allocations", "View allocations.", "both", "view", 290),
    ("allocations.edit", "Allocations", "Allocate a payment.", "both", "edit", 291),
    ("expenses.view", "Expenses", "View expenses.", "staff", "view", 300),
    ("expenses.edit", "Expenses", "Change expenses.", "staff", "edit", 301),
    ("tags.view", "Tags", "View tags.", "staff", "view", 320),
    ("tags.edit", "Tags", "Change tags.", "staff", "edit", 321),
    ("forms.view", "Forms", "View form answers.", "staff", "view", 330),
    ("forms.edit", "Forms", "Export and clear form answers.", "staff", "edit", 331),
    ("polls.view", "Polls", "View poll answers.", "staff", "view", 340),
    ("polls.edit", "Polls", "Export and clear poll answers.", "staff", "edit", 341),
)

_GRANTS = (
    ("manager", "allocations.edit"),
    ("manager", "allocations.view"),
    ("manager", "areas.edit"),
    ("manager", "areas.view"),
    ("manager", "audit_log.view"),
    ("manager", "calendar.edit"),
    ("manager", "calendar.view"),
    ("manager", "certificates.edit"),
    ("manager", "certificates.view"),
    ("manager", "console"),
    ("manager", "contacts.edit"),
    ("manager", "contacts.view"),
    ("manager", "daily_plan.edit"),
    ("manager", "daily_plan.view"),
    ("manager", "discount_codes.edit"),
    ("manager", "discount_codes.view"),
    ("manager", "enrollments.edit"),
    ("manager", "enrollments.view"),
    ("manager", "expenses.edit"),
    ("manager", "expenses.view"),
    ("manager", "families.edit"),
    ("manager", "families.view"),
    ("manager", "files.all"),
    ("manager", "files.edit"),
    ("manager", "files.view"),
    ("manager", "forms.edit"),
    ("manager", "forms.view"),
    ("manager", "guides.edit"),
    ("manager", "guides.view"),
    ("manager", "inbox.import"),
    ("manager", "instagram.view"),
    ("manager", "instances.edit"),
    ("manager", "instances.view"),
    ("manager", "invoices.edit"),
    ("manager", "invoices.view"),
    ("manager", "leads.edit"),
    ("manager", "leads.view"),
    ("manager", "mailchimp.edit"),
    ("manager", "mailchimp.view"),
    ("manager", "messenger.view"),
    ("manager", "notes.edit"),
    ("manager", "notes.view"),
    ("manager", "organisations.edit"),
    ("manager", "organisations.view"),
    ("manager", "partners.edit"),
    ("manager", "partners.view"),
    ("manager", "payments.edit"),
    ("manager", "payments.view"),
    ("manager", "polls.edit"),
    ("manager", "polls.view"),
    ("manager", "sales_analytics.view"),
    ("manager", "sales_settings.edit"),
    ("manager", "sales_settings.view"),
    ("manager", "services.edit"),
    ("manager", "services.view"),
    ("manager", "tags.edit"),
    ("manager", "tags.view"),
    ("manager", "vendors.edit"),
    ("manager", "vendors.view"),
    ("manager", "venues.edit"),
    ("manager", "venues.view"),
    ("manager", "whatsapp.import"),
    ("manager", "whatsapp.view"),
    ("instructor", "allocations.edit"),
    ("instructor", "allocations.view"),
    ("instructor", "areas.edit"),
    ("instructor", "areas.view"),
    ("instructor", "audit_log.view"),
    ("instructor", "calendar.edit"),
    ("instructor", "calendar.view"),
    ("instructor", "certificates.edit"),
    ("instructor", "certificates.view"),
    ("instructor", "console"),
    ("instructor", "contacts.edit"),
    ("instructor", "contacts.view"),
    ("instructor", "daily_plan.edit"),
    ("instructor", "daily_plan.view"),
    ("instructor", "discount_codes.edit"),
    ("instructor", "discount_codes.view"),
    ("instructor", "enrollments.edit"),
    ("instructor", "enrollments.view"),
    ("instructor", "expenses.edit"),
    ("instructor", "expenses.view"),
    ("instructor", "families.edit"),
    ("instructor", "families.view"),
    ("instructor", "files.edit"),
    ("instructor", "files.view"),
    ("instructor", "forms.edit"),
    ("instructor", "forms.view"),
    ("instructor", "guides.edit"),
    ("instructor", "guides.view"),
    ("instructor", "inbox.import"),
    ("instructor", "instagram.view"),
    ("instructor", "instances.edit"),
    ("instructor", "instances.view"),
    ("instructor", "invoices.edit"),
    ("instructor", "invoices.view"),
    ("instructor", "leads.edit"),
    ("instructor", "leads.view"),
    ("instructor", "mailchimp.edit"),
    ("instructor", "mailchimp.view"),
    ("instructor", "messenger.view"),
    ("instructor", "notes.edit"),
    ("instructor", "notes.view"),
    ("instructor", "organisations.edit"),
    ("instructor", "organisations.view"),
    ("instructor", "partners.edit"),
    ("instructor", "partners.view"),
    ("instructor", "payments.edit"),
    ("instructor", "payments.view"),
    ("instructor", "polls.edit"),
    ("instructor", "polls.view"),
    ("instructor", "sales_analytics.view"),
    ("instructor", "sales_settings.edit"),
    ("instructor", "sales_settings.view"),
    ("instructor", "services.edit"),
    ("instructor", "services.view"),
    ("instructor", "tags.edit"),
    ("instructor", "tags.view"),
    ("instructor", "vendors.edit"),
    ("instructor", "vendors.view"),
    ("instructor", "venues.edit"),
    ("instructor", "venues.view"),
    ("instructor", "whatsapp.import"),
    ("instructor", "whatsapp.view"),
    ("user", "areas.view"),
    ("user", "contacts.view"),
    ("user", "families.view"),
    ("user", "guides.view"),
    ("user", "instagram.view"),
    ("user", "instances.view"),
    ("user", "messenger.view"),
    ("user", "notes.view"),
    ("user", "organisations.view"),
    ("user", "partners.view"),
    ("user", "services.view"),
    ("user", "vendors.view"),
    ("user", "venues.view"),
    ("user", "whatsapp.view"),
)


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
    op.create_table(
        "access_grid_revision",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("version", sa.Integer(), nullable=False),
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
            for name, label, rank, editable in _GROUPS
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
                "key": key,
                "label": label,
                "description": description,
                "door": door,
                "kind": kind,
                "sort_order": sort_order,
            }
            for key, label, description, door, kind, sort_order in _SCOPES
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
            for group_name, scope_key in _GRANTS
        ],
    )
    op.execute("INSERT INTO access_grid_revision (id, version) VALUES (1, 1)")
    op.execute(
        """
        CREATE TRIGGER access_group_scopes_audit_trigger
        AFTER INSERT OR UPDATE OR DELETE ON access_group_scopes
        FOR EACH ROW EXECUTE FUNCTION audit_trigger_func();
        """
    )
    op.drop_constraint("api_keys_scope_allowed", "api_keys", type_="check")
    op.create_check_constraint(
        "api_keys_scope_allowed",
        "api_keys",
        "scope IN ('admin', 'manager', 'instructor', 'user')",
    )


def downgrade() -> None:
    op.execute(
        "DROP TRIGGER IF EXISTS access_group_scopes_audit_trigger ON access_group_scopes;"
    )
    op.execute(
        "UPDATE api_keys SET scope = 'user' WHERE scope IN ('manager', 'instructor')"
    )
    op.drop_constraint("api_keys_scope_allowed", "api_keys", type_="check")
    op.create_check_constraint(
        "api_keys_scope_allowed",
        "api_keys",
        "scope IN ('admin', 'user')",
    )
    op.drop_table("access_grid_revision")
    op.drop_table("access_group_scopes")
    op.drop_table("access_scopes")
    op.drop_table("access_groups")
