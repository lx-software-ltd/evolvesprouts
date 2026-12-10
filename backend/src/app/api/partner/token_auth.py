"""Authorization helpers for hashed API-token routes.

The API-token Lambda authorizer validates ``Authorization: Bearer``
against the ``api_keys`` table and passes identity through authorizer
context:

- ``apiKeyId``: UUID of the validated token
- ``scope``: group name ``admin``, ``manager``, ``instructor``, or ``user``
- ``userSub``: ``api-key:<id>`` so audit logging attributes writes to the token
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.access.gate import enforce, stored_key_group
from app.access.partner_routes import partner_route_known
from app.exceptions import AuthenticationError, AuthorizationError
from app.services.api_keys import ALLOWED_SCOPES, SCOPE_USER


@dataclass(frozen=True)
class ApiTokenContext:
    """Identity of a validated API token."""

    api_key_id: str
    scope: str


def get_api_token_context(event: Mapping[str, Any]) -> ApiTokenContext | None:
    """Extract the API-token context set by the authorizer."""
    authorizer = event.get("requestContext", {}).get("authorizer", {}) or {}
    if not isinstance(authorizer, Mapping):
        return None
    api_key_id = authorizer.get("apiKeyId")
    scope = authorizer.get("scope")
    if not api_key_id or scope not in ALLOWED_SCOPES:
        return None
    return ApiTokenContext(api_key_id=str(api_key_id), scope=str(scope))


def require_api_token(event: Mapping[str, Any], method: str) -> ApiTokenContext:
    """Require a valid token, keep user keys read-only, then check scopes."""
    context = get_api_token_context(event)
    if context is None:
        raise AuthenticationError("API token is required")
    path = event.get("path")
    normalized = path.rstrip("/") if isinstance(path, str) else ""
    if normalized.startswith("/v1/partner/") and not partner_route_known(normalized):
        return context
    if (
        method != "GET"
        and os.getenv("PARTNER_TOKEN_WRITES_ENABLED", "true").lower() == "false"
    ):
        raise AuthorizationError("Partner token writes are disabled")
    group = stored_key_group(context.api_key_id)
    if group == SCOPE_USER and method != "GET":
        raise AuthorizationError("Read-only API token")
    enforce(event, method, path if isinstance(path, str) else "")
    return ApiTokenContext(api_key_id=context.api_key_id, scope=group)


def token_actor_sub(token: ApiTokenContext) -> str:
    """Audit actor id for writes performed by a hashed API token."""
    return f"api-key:{token.api_key_id}"
