"""Permissions grid and the signed-in caller's scopes."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.access.catalog import effective_group, normalize_editable_grants
from app.access.grants import grants_for, grid_payload, save_grid
from app.api.admin_request import (
    parse_body,
    request_id,
    require_admin_identity,
    route_has_prefix,
    split_route_parts,
)
from app.exceptions import AuthorizationError, ValidationError
from app.utils import json_response, method_not_allowed, not_found


def handle_admin_access_request(
    event: Mapping[str, Any],
    method: str,
    path: str,
) -> dict[str, Any]:
    """Handle /v1/admin/access-scopes and /v1/admin/me/scopes."""
    parts = split_route_parts(path)
    identity = require_admin_identity(event)
    if route_has_prefix(parts, "admin", "me", "scopes") and len(parts) == 3:
        if method != "GET":
            return method_not_allowed(event)
        return _me(event, identity.groups)
    if route_has_prefix(parts, "admin", "access-scopes") and len(parts) == 2:
        if method == "GET":
            return json_response(200, grid_payload(), event=event)
        if method == "PUT":
            return _save(event, identity)
        return method_not_allowed(event)
    return not_found(event)


def _me(event: Mapping[str, Any], groups: set[str]) -> dict[str, Any]:
    group = effective_group(groups) or ""
    scopes = sorted(grants_for(group)) if group else []
    return json_response(
        200,
        {"group": group, "scopes": scopes, "access": group == "admin"},
        event=event,
    )


def _save(event: Mapping[str, Any], identity: Any) -> dict[str, Any]:
    if effective_group(identity.groups) != "admin":
        raise AuthorizationError("Admin access is required")
    body = parse_body(event)
    raw = body.get("grants")
    if not isinstance(raw, dict):
        raise ValidationError("grants is required", field="grants")
    parsed: dict[str, dict[str, bool]] = {}
    for key, cell in raw.items():
        if not isinstance(key, str) or not isinstance(cell, dict):
            raise ValidationError("grants entries must be objects", field="grants")
        parsed[key] = {}
        for group in ("manager", "instructor", "user"):
            value = cell.get(group, False)
            if not isinstance(value, bool):
                raise ValidationError(
                    f"{key} {group} must be a boolean", field="grants"
                )
            parsed[key][group] = value
        if "admin" in cell and cell.get("admin") is not True:
            raise ValidationError("admin column is fixed", field="grants")
    version = body.get("version")
    if isinstance(version, bool) or not isinstance(version, int):
        raise ValidationError("version is required", field="version")
    try:
        normalize_editable_grants(parsed)
    except (TypeError, ValueError) as exc:
        raise ValidationError(str(exc), field="grants") from exc
    payload = save_grid(
        parsed,
        actor_sub=identity.user_sub,
        request_id=request_id(event),
        version=version,
    )
    return json_response(200, payload, event=event)
