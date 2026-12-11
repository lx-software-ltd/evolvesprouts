"""Enforce the scope grid on the staff door and the token door."""

from __future__ import annotations

import contextvars
import json
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from app.access.catalog import ACCESS_SENTINEL, effective_group
from app.access.grants import grants_for, invalidate_grant_cache
from app.access.partner_routes import partner_route_known
from app.access.registry import AUTHENTICATED, reclassify_scopes, required_scopes
from app.access.stored import stored_types
from app.api.admin_request import extract_identity
from app.exceptions import AppError, AuthenticationError, AuthorizationError
from app.utils import json_response, not_found
from app.utils.logging import get_logger
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

logger = get_logger(__name__)

_request_keys: contextvars.ContextVar[dict[str, str] | None] = contextvars.ContextVar(
    "access_key_groups", default=None
)


def begin_access_reads() -> None:
    """Drop grant and key rows cached for the previous invocation."""
    _request_keys.set(None)
    invalidate_grant_cache()


def access_denied_response(
    event: Mapping[str, Any],
    method: str,
    path: str,
) -> dict[str, Any] | None:
    """Return a 403 response, or None when the call may continue."""
    normalized = path.rstrip("/") or "/"
    if normalized.startswith("/v1/partner/") and not partner_route_known(normalized):
        return not_found(event)
    try:
        enforce(event, method, path)
    except AppError as exc:
        return json_response(exc.status_code, exc.to_dict(), event=event)
    return None


def enforce(event: Mapping[str, Any], method: str, path: str) -> None:
    """Raise when the caller's group lacks a scope for this route."""
    query = _query(event)
    body = _body(event, method)
    stored = stored_types(path)
    needed = required_scopes(path, method, query=query, body=body, stored=stored)
    if needed is None or needed == AUTHENTICATED:
        if needed == AUTHENTICATED and not _authenticated(event):
            raise AuthorizationError("Authenticated user is required")
        return
    if needed == ():
        raise AuthorizationError("This route is not granted to any scope")
    if path.startswith("/v1/partner/") and not _authorizer(event).get("apiKeyId"):
        raise AuthenticationError("API token is required")
    group = _caller_group(event, path)
    if group is None:
        raise AuthorizationError("No access group")
    if path.startswith("/v1/partner/") and group == "user" and method.upper() != "GET":
        raise AuthorizationError("Read-only API token")
    if ACCESS_SENTINEL in needed:
        if group != "admin":
            raise AuthorizationError("Admin access is required")
        return
    held = grants_for(group)
    if not any(scope in held for scope in needed):
        raise AuthorizationError("Missing scope")
    extra = reclassify_scopes(path, method, stored=stored, body=body)
    if extra and not any(scope in held for scope in extra):
        raise AuthorizationError("Missing scope")


def has_scope(event: Mapping[str, Any], scope_key: str) -> bool:
    """True when the caller's effective group includes the scope."""
    path = event.get("path")
    group = _caller_group(event, path if isinstance(path, str) else "")
    if group is None:
        return False
    return scope_key in grants_for(group)


def _key_engine() -> Any:
    """Engine used to re-read a key. Tests replace this with the same schema."""
    from app.db.engine import get_engine

    return get_engine()


def stored_key_group(key_id: str) -> str:
    """Re-read the key's group. A missing, expired, or unreadable key is denied."""
    cached = _request_keys.get()
    if cached is not None and key_id in cached:
        return cached[key_id]
    group = _read_stored_key(key_id)
    remembered = dict(cached or {})
    remembered[key_id] = group
    _request_keys.set(remembered)
    return group


def _read_stored_key(key_id: str) -> str:
    try:
        from app.db.models.api_key import ApiKey

        with Session(_key_engine()) as session:
            row = session.get(ApiKey, UUID(key_id))
    except (SQLAlchemyError, RuntimeError, OSError, ValueError) as exc:
        logger.warning(  # nosemgrep: python.lang.security.audit.logging.logger-credential-leak.python-logger-credential-disclosure
            "api_key_group_reread_failed %s", type(exc).__name__
        )
        raise AuthorizationError("API token is not valid") from exc
    if row is None or row.revoked_at is not None:
        raise AuthorizationError("API token is revoked")
    expires_at = row.expires_at
    if expires_at is not None:
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=UTC)
        if expires_at <= datetime.now(UTC):
            raise AuthorizationError("API token is expired")
    return str(row.scope)


def _caller_group(event: Mapping[str, Any], path: str) -> str | None:
    if path.startswith("/v1/partner/"):
        authorizer = _authorizer(event)
        key_id = str(authorizer.get("apiKeyId") or "")
        if not key_id:
            return effective_group([str(authorizer.get("scope") or "")])
        return effective_group([stored_key_group(key_id)])
    identity = extract_identity(event)
    return effective_group(identity.groups)


def _authenticated(event: Mapping[str, Any]) -> bool:
    identity = extract_identity(event)
    return bool(identity.user_sub)


def _authorizer(event: Mapping[str, Any]) -> Mapping[str, Any]:
    request_context = event.get("requestContext")
    if not isinstance(request_context, Mapping):
        return {}
    authorizer = request_context.get("authorizer")
    if not isinstance(authorizer, Mapping):
        return {}
    return authorizer


def _query(event: Mapping[str, Any]) -> dict[str, Any]:
    params = event.get("queryStringParameters")
    if isinstance(params, Mapping):
        return dict(params)
    return {}


def _body(event: Mapping[str, Any], method: str) -> dict[str, Any]:
    if method.upper() not in {"POST", "PUT", "PATCH"}:
        return {}
    raw = event.get("body") or ""
    if not isinstance(raw, str) or not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    if isinstance(parsed, dict):
        return parsed
    return {}
