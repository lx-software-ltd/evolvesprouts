"""Partner routes that exist. Anything else under /v1/partner is not a route."""

from __future__ import annotations

import re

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


def _compile(template: str) -> re.Pattern[str]:
    parts: list[str] = []
    for segment in template.strip("/").split("/"):
        if segment.startswith("{") and segment.endswith("}"):
            parts.append(r"[^/]+")
        else:
            parts.append(re.escape(segment))
    return re.compile("^/" + "/".join(parts) + "$")


_PATTERNS = tuple(_compile(template) for template in PARTNER_ROUTE_TEMPLATES)


def partner_route_known(path: str) -> bool:
    """True when path is a partner route in the API spec, ignoring a trailing slash."""
    normalized = path.rstrip("/") or "/"
    return any(pattern.match(normalized) for pattern in _PATTERNS)
