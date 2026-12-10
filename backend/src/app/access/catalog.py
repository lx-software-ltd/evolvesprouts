"""Scope catalogue shared by staff users and API keys.

Admin holds every scope in code. Manager, Instructor, and User are stored.
Access (changing groups and this grid) is not a scope row.
"""

from __future__ import annotations

from dataclasses import dataclass

GROUP_ORDER = ("admin", "manager", "instructor", "user")
EDITABLE_GROUPS = ("manager", "instructor", "user")
ACCESS_SENTINEL = "__access__"


@dataclass(frozen=True)
class ScopeDef:
    """One grid row."""

    key: str
    label: str
    description: str
    door: str
    kind: str
    sort_order: int


def _row(
    order: int,
    key: str,
    label: str,
    description: str,
    door: str,
    kind: str,
) -> ScopeDef:
    return ScopeDef(key, label, description, door, kind, order)


SCOPES: tuple[ScopeDef, ...] = (
    _row(10, "console", "Console", "Open the staff app.", "staff", "flag"),
    _row(20, "audit_log.view", "Audit log", "Read audit history.", "staff", "view"),
    _row(
        30,
        "files.view",
        "Files",
        "View files on the staff Assets screen and granted files.",
        "staff",
        "view",
    ),
    _row(31, "files.edit", "Files", "Change non-guide files.", "staff", "edit"),
    _row(
        32,
        "files.all",
        "All files",
        "Skip the grant check on /v1/user/assets.",
        "staff",
        "flag",
    ),
    _row(40, "guides.view", "Guides", "View website guides.", "both", "view"),
    _row(
        41, "guides.edit", "Guides", "Add, publish, and delete guides.", "both", "edit"
    ),
    _row(
        50,
        "contacts.view",
        "Contacts",
        "View contacts, search, and the map.",
        "both",
        "view",
    ),
    _row(51, "contacts.edit", "Contacts", "Change and merge contacts.", "both", "edit"),
    _row(60, "notes.view", "Notes", "View notes on a contact.", "both", "view"),
    _row(61, "notes.edit", "Notes", "Change notes on a contact.", "both", "edit"),
    _row(70, "families.view", "Families", "View families and members.", "both", "view"),
    _row(
        71, "families.edit", "Families", "Change families and members.", "both", "edit"
    ),
    _row(
        80,
        "organisations.view",
        "Organisations",
        "View organisations that are not vendors or partners.",
        "both",
        "view",
    ),
    _row(
        81,
        "organisations.edit",
        "Organisations",
        "Change those organisations.",
        "both",
        "edit",
    ),
    _row(90, "mailchimp.view", "Mailchimp", "View sync status.", "staff", "view"),
    _row(91, "mailchimp.edit", "Mailchimp", "Start a sync.", "staff", "edit"),
    _row(100, "vendors.view", "Vendors", "View vendor organisations.", "both", "view"),
    _row(
        101, "vendors.edit", "Vendors", "Change vendor organisations.", "both", "edit"
    ),
    _row(
        110,
        "partners.view",
        "Partners",
        "View partner organisations on Services → Partners.",
        "both",
        "view",
    ),
    _row(
        111,
        "partners.edit",
        "Partners",
        "Change partner organisations.",
        "both",
        "edit",
    ),
    _row(120, "venues.view", "Venues", "View locations.", "both", "view"),
    _row(121, "venues.edit", "Venues", "Change locations.", "both", "edit"),
    _row(130, "areas.view", "Areas", "View geographic areas.", "both", "view"),
    _row(131, "areas.edit", "Areas", "Change geographic areas.", "both", "edit"),
    _row(
        140, "whatsapp.view", "WhatsApp", "View WhatsApp conversations.", "both", "view"
    ),
    _row(
        141,
        "whatsapp.import",
        "WhatsApp import",
        "Import a WhatsApp export.",
        "staff",
        "flag",
    ),
    _row(
        150,
        "messenger.view",
        "Messenger",
        "View Messenger conversations.",
        "both",
        "view",
    ),
    _row(
        160,
        "instagram.view",
        "Instagram",
        "View Instagram conversations.",
        "both",
        "view",
    ),
    _row(
        161,
        "inbox.import",
        "Inbox import",
        "Backfill Messenger and Instagram.",
        "staff",
        "flag",
    ),
    _row(170, "services.view", "Service catalogue", "View services.", "both", "view"),
    _row(171, "services.edit", "Service catalogue", "Change services.", "both", "edit"),
    _row(
        180, "instances.view", "Instances", "View scheduled instances.", "both", "view"
    ),
    _row(
        181,
        "instances.edit",
        "Instances",
        "Change scheduled instances.",
        "both",
        "edit",
    ),
    _row(190, "enrollments.view", "Enrollments", "View enrollments.", "staff", "view"),
    _row(
        191, "enrollments.edit", "Enrollments", "Change enrollments.", "staff", "edit"
    ),
    _row(
        200,
        "discount_codes.view",
        "Discount codes",
        "View discount codes.",
        "staff",
        "view",
    ),
    _row(
        201,
        "discount_codes.edit",
        "Discount codes",
        "Change discount codes.",
        "staff",
        "edit",
    ),
    _row(
        210,
        "certificates.view",
        "Certificates",
        "View completion certificates.",
        "staff",
        "view",
    ),
    _row(
        211,
        "certificates.edit",
        "Certificates",
        "Change completion certificates.",
        "staff",
        "edit",
    ),
    _row(220, "calendar.view", "Calendar", "View manual blocks.", "staff", "view"),
    _row(221, "calendar.edit", "Calendar", "Change manual blocks.", "staff", "edit"),
    _row(230, "leads.view", "Leads", "View the sales pipeline.", "staff", "view"),
    _row(231, "leads.edit", "Leads", "Change leads.", "staff", "edit"),
    _row(240, "daily_plan.view", "Daily plan", "View the daily plan.", "staff", "view"),
    _row(
        241, "daily_plan.edit", "Daily plan", "Change the daily plan.", "staff", "edit"
    ),
    _row(
        250,
        "sales_analytics.view",
        "Sales analytics",
        "View lead analytics.",
        "staff",
        "view",
    ),
    _row(
        260,
        "sales_settings.view",
        "Sales settings",
        "View lead settings.",
        "staff",
        "view",
    ),
    _row(
        261,
        "sales_settings.edit",
        "Sales settings",
        "Change lead settings.",
        "staff",
        "edit",
    ),
    _row(
        270,
        "invoices.view",
        "Client invoices",
        "View invoices and export.",
        "both",
        "view",
    ),
    _row(
        271,
        "invoices.edit",
        "Client invoices",
        "Draft, issue, void, and email invoices.",
        "both",
        "edit",
    ),
    _row(280, "payments.view", "Payments", "View payments.", "both", "view"),
    _row(
        281,
        "payments.edit",
        "Payments",
        "Record, confirm, refund, and delete payments.",
        "both",
        "edit",
    ),
    _row(290, "allocations.view", "Allocations", "View allocations.", "both", "view"),
    _row(291, "allocations.edit", "Allocations", "Allocate a payment.", "both", "edit"),
    _row(300, "expenses.view", "Expenses", "View expenses.", "staff", "view"),
    _row(301, "expenses.edit", "Expenses", "Change expenses.", "staff", "edit"),
    _row(320, "tags.view", "Tags", "View tags.", "staff", "view"),
    _row(321, "tags.edit", "Tags", "Change tags.", "staff", "edit"),
    _row(330, "forms.view", "Forms", "View form answers.", "staff", "view"),
    _row(331, "forms.edit", "Forms", "Export and clear form answers.", "staff", "edit"),
    _row(340, "polls.view", "Polls", "View poll answers.", "staff", "view"),
    _row(341, "polls.edit", "Polls", "Export and clear poll answers.", "staff", "edit"),
)

SCOPE_BY_KEY = {scope.key: scope for scope in SCOPES}
ALL_SCOPE_KEYS = frozenset(SCOPE_BY_KEY)

USER_SCOPE_KEYS = frozenset(
    {
        "guides.view",
        "contacts.view",
        "notes.view",
        "families.view",
        "organisations.view",
        "vendors.view",
        "partners.view",
        "venues.view",
        "areas.view",
        "whatsapp.view",
        "messenger.view",
        "instagram.view",
        "services.view",
        "instances.view",
    }
)
MANAGER_SCOPE_KEYS = ALL_SCOPE_KEYS
INSTRUCTOR_SCOPE_KEYS = ALL_SCOPE_KEYS - {"files.all"}

SEED_GRANTS: dict[str, frozenset[str]] = {
    "manager": MANAGER_SCOPE_KEYS,
    "instructor": INSTRUCTOR_SCOPE_KEYS,
    "user": USER_SCOPE_KEYS,
}

GROUPS = (
    ("admin", "Admin", 1, False),
    ("manager", "Manager", 2, True),
    ("instructor", "Instructor", 3, True),
    ("user", "User", 4, True),
)


def view_key_for(scope_key: str) -> str | None:
    """Return the view scope implied by an edit scope."""
    scope = SCOPE_BY_KEY.get(scope_key)
    if scope is None or scope.kind != "edit":
        return None
    return scope_key[: -len(".edit")] + ".view"


def effective_group(groups: set[str] | list[str]) -> str | None:
    """Highest known group. Unknown names, including a provider group, grant nothing."""
    normalized = {group.lower() for group in groups if isinstance(group, str)}
    for name in GROUP_ORDER:
        if name in normalized:
            return name
    return None


def group_outranks(candidate: str | None, actor: str | None) -> bool:
    """True when ``candidate`` ranks strictly above ``actor``.

    A missing or unknown group sits below every named group.
    """

    def _rank(name: str | None) -> int:
        key = name.lower() if isinstance(name, str) else ""
        if key in GROUP_ORDER:
            return GROUP_ORDER.index(key)
        return len(GROUP_ORDER)

    return _rank(candidate) < _rank(actor)


MONEY_SCOPE_KEYS = frozenset(
    {
        "invoices.view",
        "invoices.edit",
        "payments.view",
        "payments.edit",
        "allocations.view",
        "allocations.edit",
    }
)


def normalize_editable_grants(
    raw: dict[str, dict[str, bool]],
) -> dict[str, dict[str, bool]]:
    """Reject a grid that breaks edit-implies-view or the Manager superset."""
    unknown = set(raw) - set(SCOPE_BY_KEY)
    if unknown:
        raise ValueError("unknown scope")
    result: dict[str, dict[str, bool]] = {}
    for scope in SCOPES:
        cell = raw.get(scope.key, {})
        parsed: dict[str, bool] = {}
        for group in EDITABLE_GROUPS:
            value = cell.get(group, False)
            if not isinstance(value, bool):
                raise TypeError(f"{scope.key} {group} must be a boolean")
            parsed[group] = value
        result[scope.key] = parsed
        if "admin" in cell and cell.get("admin") is not True:
            raise ValueError("admin column is fixed")
    for scope in SCOPES:
        view_key = view_key_for(scope.key) if scope.kind == "edit" else None
        for group in EDITABLE_GROUPS:
            if view_key and result[scope.key][group] and not result[view_key][group]:
                raise ValueError(f"{scope.key} {group} requires {view_key}")
            if (
                group != "manager"
                and result[scope.key][group]
                and not result[scope.key]["manager"]
            ):
                raise ValueError(f"{scope.key} manager must include this scope")
    return result
