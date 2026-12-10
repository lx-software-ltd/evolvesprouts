"""Map a request to the scopes that allow it.

An unmapped staff, user-asset, or partner route is denied. Public routes
return None and skip the check. A caller needs any one scope in the tuple.
``__access__`` means the caller's effective group must be admin.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.access.catalog import ACCESS_SENTINEL
from app.access.partner_routes import partner_route_known

AUTHENTICATED = ("__authenticated__",)
Decision = tuple[str, ...] | None


def required_scopes(
    path: str,
    method: str,
    *,
    query: Mapping[str, Any] | None = None,
    body: Mapping[str, Any] | None = None,
    stored: Mapping[str, str] | None = None,
) -> Decision:
    """Return scopes that allow the call, an empty tuple to deny, or None to skip."""
    normalized = path.rstrip("/") or "/"
    if not _protected(normalized):
        return None
    if normalized.startswith("/v1/partner/") and not partner_route_known(normalized):
        return None
    if normalized.startswith("/v1/user/assets"):
        return AUTHENTICATED
    found = _match(normalized, method.upper(), query or {}, body or {}, stored or {})
    if found is None:
        return ()
    return found


def _protected(path: str) -> bool:
    return path.startswith(("/v1/admin", "/v1/user/", "/v1/partner/"))


def _level(method: str, view: str, edit: str) -> tuple[str, ...]:
    if method == "GET":
        return (view,)
    return (edit,)


def _match(
    path: str,
    method: str,
    query: Mapping[str, Any],
    body: Mapping[str, Any],
    stored: Mapping[str, str],
) -> Decision:
    if path.startswith("/v1/admin/me/scopes"):
        return ("console",)
    if path.startswith("/v1/admin/access-scopes"):
        if method == "GET":
            return ("console",)
        return (ACCESS_SENTINEL,)
    if path.startswith(
        ("/v1/admin/cognito-users", "/v1/admin/api-keys", "/v1/admin/users")
    ):
        return (ACCESS_SENTINEL,)
    if path.startswith("/v1/admin/instructors"):
        return ("instances.view",)
    if path.startswith("/v1/admin/audit-logs"):
        return ("audit_log.view",)
    if path.startswith("/v1/admin/families/picker"):
        return ("families.view", "enrollments.edit", "invoices.edit")
    if path.startswith("/v1/admin/organizations/picker"):
        return (
            "organisations.view",
            "vendors.view",
            "partners.view",
            "enrollments.edit",
            "invoices.edit",
        )
    if "/mailchimp" in path:
        return _level(method, "mailchimp.view", "mailchimp.edit")
    if path.startswith(("/v1/admin/contacts/search", "/v1/partner/contacts/search")):
        return ("contacts.view", "enrollments.edit", "invoices.edit")
    if path.startswith(("/v1/admin/tags", "/v1/admin/contacts/tags")):
        return _level(method, "tags.view", "tags.edit")
    if "/notes" in path and (
        "/contacts/" in path or path.startswith("/v1/partner/contacts")
    ):
        return _level(method, "notes.view", "notes.edit")
    if "/contacts" in path:
        return _level(method, "contacts.view", "contacts.edit")
    if "/families" in path:
        return _level(method, "families.view", "families.edit")
    if "/organizations" in path:
        return _organisation_scopes(method, query, body, stored)
    if path.startswith("/v1/admin/whatsapp/import"):
        return ("whatsapp.import",)
    if "/whatsapp" in path:
        return ("whatsapp.view",)
    if path.startswith("/v1/admin/meta/import"):
        return ("inbox.import",)
    if "/meta" in path:
        return _meta_scopes(query, stored)
    if "/geographic-areas" in path:
        return _level(method, "areas.view", "areas.edit")
    if "/locations" in path:
        return _level(method, "venues.view", "venues.edit")
    if "/daily-plan" in path:
        return _level(method, "daily_plan.view", "daily_plan.edit")
    if "/analytics" in path and "/leads" in path:
        return ("sales_analytics.view",)
    if "/leads/settings" in path:
        return _level(method, "sales_settings.view", "sales_settings.edit")
    if "/leads" in path:
        return _level(method, "leads.view", "leads.edit")
    if "/enrollments" in path and "/billing/" not in path:
        return _level(method, "enrollments.view", "enrollments.edit")
    if "/instances" in path or path.startswith("/v1/partner/services/instances"):
        return _level(method, "instances.view", "instances.edit")
    if "discount-code" in path:
        return _level(method, "discount_codes.view", "discount_codes.edit")
    if path.startswith(("/v1/admin/services", "/v1/partner/services")):
        return _level(method, "services.view", "services.edit")
    if path.startswith("/v1/admin/discount-codes"):
        return _level(method, "discount_codes.view", "discount_codes.edit")
    if "completion-certificates" in path:
        return _level(method, "certificates.view", "certificates.edit")
    if path.startswith("/v1/admin/expenses"):
        return _level(method, "expenses.view", "expenses.edit")
    if "/billing/" in path or path.endswith("/billing"):
        return _billing_scopes(path, method)
    if path.startswith("/v1/admin/tags") or "/tags" in path:
        return _level(method, "tags.view", "tags.edit")
    if "/manual-blocks" in path or "/calendar" in path:
        return _level(method, "calendar.view", "calendar.edit")
    if path.startswith("/v1/admin/forms"):
        return _level(method, "forms.view", "forms.edit")
    if path.startswith("/v1/admin/polls"):
        return _level(method, "polls.view", "polls.edit")
    if "/guides" in path:
        return _level(method, "guides.view", "guides.edit")
    if "/assets" in path:
        return _asset_scopes(method, query, body, stored)
    return None


def reclassify_scopes(
    path: str,
    method: str,
    *,
    stored: Mapping[str, str],
    body: Mapping[str, Any],
) -> tuple[str, ...] | None:
    """Scopes for a body that changes the stored type. Both sides are required."""
    if method in {"GET", "HEAD"} or not stored:
        return None
    old_asset = _named(stored, "asset_type", "assetType")
    new_asset = _named(body, "asset_type", "assetType")
    if old_asset and new_asset and old_asset != new_asset:
        return _asset_scopes(method, {}, {"asset_type": new_asset}, {})
    old_rel = str(stored.get("relationship_type") or "")
    new_rel = str(body.get("relationship_type") or "")
    if old_rel and new_rel and old_rel.lower() != new_rel.lower():
        return _organisation_scopes(method, {}, {"relationship_type": new_rel}, {})
    return None


def _organisation_scopes(
    method: str,
    query: Mapping[str, Any],
    body: Mapping[str, Any],
    stored: Mapping[str, str] | None = None,
) -> tuple[str, ...]:
    relationship = str(
        (stored or {}).get("relationship_type")
        or query.get("relationship_type")
        or body.get("relationship_type")
        or ""
    ).lower()
    if relationship == "vendor":
        return _level(method, "vendors.view", "vendors.edit")
    if relationship == "partner":
        return _level(method, "partners.view", "partners.edit")
    if method == "GET" and not stored and not relationship:
        return ("organisations.view", "vendors.view", "partners.view")
    return _level(method, "organisations.view", "organisations.edit")


def _billing_scopes(path: str, method: str) -> tuple[str, ...]:
    if path.endswith("/export"):
        return ("invoices.view",)
    if "resolve-bill-to" in path or "recent-for-invoicing" in path:
        return ("invoices.edit",)
    if "/payments" in path and method == "DELETE":
        return ("payments.edit",)
    if "/payments" in path:
        return _level(method, "payments.view", "payments.edit")
    if "/allocations" in path:
        return _level(method, "allocations.view", "allocations.edit")
    return _level(method, "invoices.view", "invoices.edit")


def _meta_scopes(
    query: Mapping[str, Any], stored: Mapping[str, str]
) -> tuple[str, ...]:
    channel = str(stored.get("channel") or query.get("channel") or "").lower()
    if channel in {"facebook", "messenger"}:
        return ("messenger.view",)
    if channel == "instagram":
        return ("instagram.view",)
    return ("messenger.view", "instagram.view")


def _named(mapping: Mapping[str, Any], *keys: str) -> str:
    for key in keys:
        raw = mapping.get(key)
        if raw is not None and str(raw).strip():
            return str(raw).strip()
    return ""


def _asset_kind(
    query: Mapping[str, Any],
    body: Mapping[str, Any],
    stored: Mapping[str, str] | None,
) -> str:
    """Stored type wins. Otherwise accept the handler's asset_type and assetType."""
    stored_type = _named(stored or {}, "asset_type", "assetType")
    if stored_type:
        return stored_type
    return _named(query, "asset_type", "assetType") or _named(
        body, "asset_type", "assetType"
    )


def _asset_scopes(
    method: str,
    query: Mapping[str, Any],
    body: Mapping[str, Any],
    stored: Mapping[str, str] | None = None,
) -> tuple[str, ...]:
    asset_type = _asset_kind(query, body, stored)
    if asset_type == "guide":
        return _level(method, "guides.view", "guides.edit")
    if asset_type:
        return _level(method, "files.view", "files.edit")
    if method == "GET":
        return ("files.view", "guides.view")
    return ("files.edit",)
