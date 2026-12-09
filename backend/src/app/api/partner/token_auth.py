"""Authorization helpers for hashed API-token routes.

The API-token Lambda authorizer validates ``Authorization: Bearer``
against the ``api_keys`` table and passes identity through authorizer
context:

- ``apiKeyId``: UUID of the validated token
- ``scope``: ``admin`` (full access) or ``user`` (GET only)
- ``userSub``: ``api-key:<id>`` so audit logging attributes writes to the token
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.api.partner.key_notify import report_token_use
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
    """Require a valid token and enforce user-scope GET-only access."""
    context = get_api_token_context(event)
    if context is None:
        raise AuthenticationError("API token is required")
    report_token_use(event, context.api_key_id, context.scope, method)
    if context.scope == SCOPE_USER and method != "GET":
        raise AuthorizationError("Read-only API token")
    return context


def token_actor_sub(token: ApiTokenContext) -> str:
    """Audit actor id for writes performed by a hashed API token."""
    return f"api-key:{token.api_key_id}"
