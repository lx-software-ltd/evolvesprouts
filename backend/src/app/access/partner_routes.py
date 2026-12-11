"""Partner routes that exist. Anything else under /v1/partner is not a route.

The template tuple is the only route list. Handlers ask this module whether
a path matches their prefix, so a handler does not keep a second grammar.
"""

from __future__ import annotations

PARTNER_ROUTE_TEMPLATES: tuple[str, ...] = (
    "/v1/partner/whatsapp/conversations",
    "/v1/partner/whatsapp/conversations/{id}/messages",
    "/v1/partner/meta/conversations",
    "/v1/partner/meta/conversations/{id}/messages",
    "/v1/partner/contacts",
    "/v1/partner/contacts/merge",
    "/v1/partner/contacts/{id}",
    "/v1/partner/contacts/{id}/notes",
    "/v1/partner/contacts/{id}/notes/{note_id}",
    "/v1/partner/families",
    "/v1/partner/families/{id}",
    "/v1/partner/families/{id}/members",
    "/v1/partner/families/{id}/members/{member_id}",
    "/v1/partner/organizations",
    "/v1/partner/organizations/{id}",
    "/v1/partner/organizations/{id}/members",
    "/v1/partner/organizations/{id}/members/{member_id}",
    "/v1/partner/locations",
    "/v1/partner/locations/geocode",
    "/v1/partner/locations/{id}",
    "/v1/partner/geographic-areas",
    "/v1/partner/services",
    "/v1/partner/services/instances",
    "/v1/partner/services/{id}",
    "/v1/partner/services/{id}/instances",
    "/v1/partner/services/{id}/instances/{instance_id}",
    "/v1/partner/guides",
    "/v1/partner/guides/{id}",
    "/v1/partner/guides/{id}/publish",
    "/v1/partner/billing/payments",
    "/v1/partner/billing/payments/{id}",
    "/v1/partner/billing/payments/{id}/confirm",
    "/v1/partner/billing/enrollments/recent-for-invoicing",
    "/v1/partner/billing/invoices",
    "/v1/partner/billing/invoices/{id}",
    "/v1/partner/billing/invoices/{id}/pdf",
    "/v1/partner/billing/invoices/{id}/issue",
    "/v1/partner/billing/invoices/{id}/void",
    "/v1/partner/billing/invoices/{id}/email",
    "/v1/partner/billing/allocations",
)


def partner_route_known(path: str) -> bool:
    """True when the path matches a partner template, ignoring a trailing slash."""
    normalized = path.rstrip("/") or "/"
    return any(_matches(normalized, template) for template in PARTNER_ROUTE_TEMPLATES)


def route_known_under(path: str, prefix: str) -> bool:
    """True when the path matches a template owned by the handler at prefix."""
    normalized = path.rstrip("/") or "/"
    prefix_n = prefix.rstrip("/")
    if normalized != prefix_n and not normalized.startswith(prefix_n + "/"):
        return False
    return partner_route_known(normalized)


def _matches(path: str, template: str) -> bool:
    actual = _segments(path)
    expected = _segments(template)
    if len(actual) != len(expected):
        return False
    for got, exp in zip(actual, expected, strict=True):
        if exp.startswith("{") and exp.endswith("}") and got:
            continue
        if got != exp:
            return False
    return True


def _segments(path: str) -> tuple[str, ...]:
    return tuple(part for part in path.split("/") if part)
