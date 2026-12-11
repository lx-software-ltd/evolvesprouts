"""Partner routes that exist. Anything else under /v1/partner is not a route."""

from __future__ import annotations

from collections.abc import Callable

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
    """True when a partner handler owns the path, ignoring a trailing slash.

    Each handler exposes ``route_exists``. The scope check uses that answer
    so an unknown sub-route is 404 before a grant is read.
    """
    normalized = path.rstrip("/") or "/"
    return any(exists(normalized) for exists in _handler_route_checks())


def _handler_route_checks() -> tuple[Callable[[str], bool], ...]:
    """Import handlers lazily. They import token auth, which imports this module."""
    from app.api.partner.billing import route_exists as billing_exists
    from app.api.partner.contacts import route_exists as contacts_exists
    from app.api.partner.families import route_exists as families_exists
    from app.api.partner.geographic_areas import route_exists as areas_exists
    from app.api.partner.guides import route_exists as guides_exists
    from app.api.partner.instances import route_exists as instances_exists
    from app.api.partner.locations import route_exists as locations_exists
    from app.api.partner.meta_conversations import route_exists as meta_exists
    from app.api.partner.organizations import route_exists as organizations_exists
    from app.api.partner.services import route_exists as services_exists
    from app.api.partner.whatsapp_conversations import route_exists as whatsapp_exists

    return (
        billing_exists,
        contacts_exists,
        families_exists,
        areas_exists,
        guides_exists,
        instances_exists,
        locations_exists,
        meta_exists,
        organizations_exists,
        services_exists,
        whatsapp_exists,
    )
