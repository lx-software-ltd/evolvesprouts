"""Admin handlers for managing hashed API tokens."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.access.catalog import MONEY_SCOPE_KEYS
from app.access.grants import grants_for
from app.api.admin_request import (
    encode_created_cursor,
    parse_body,
    parse_created_cursor,
    parse_limit,
    parse_uuid,
    query_param,
    request_id,
    require_admin_identity,
    route_has_prefix,
    split_route_parts,
)
from app.api.admin_validators import MAX_NAME_LENGTH, validate_string_length
from app.db.audit import set_audit_context
from app.db.engine import get_engine
from app.db.models.api_key import ApiKey
from app.db.repositories.api_key import ApiKeyRepository
from app.exceptions import NotFoundError, ValidationError
from app.services.api_keys import ALLOWED_SCOPES, SCOPE_ADMIN, generate_api_key
from app.utils import json_response, method_not_allowed, not_found, parse_datetime
from app.utils.logging import get_logger

logger = get_logger(__name__)


def handle_admin_api_keys_request(
    event: Mapping[str, Any],
    method: str,
    path: str,
) -> dict[str, Any]:
    """Handle /v1/admin/api-keys routes (list, create, revoke)."""
    parts = split_route_parts(path)
    if not route_has_prefix(parts, "admin", "api-keys"):
        return not_found(event)

    identity = require_admin_identity(event)

    resource_id = parts[2] if len(parts) == 3 else None
    if len(parts) > 3:
        return not_found(event)

    if method == "GET" and resource_id is None:
        return _list_api_keys(event)
    if method == "POST" and resource_id is None:
        return _create_api_key(event, actor_sub=identity.user_sub)
    if method == "PATCH" and resource_id is not None:
        return _update_api_key_group(event, resource_id, actor_sub=identity.user_sub)
    if method == "DELETE" and resource_id is not None:
        return _revoke_api_key(event, resource_id, actor_sub=identity.user_sub)
    return method_not_allowed(event)


def _list_api_keys(event: Mapping[str, Any]) -> dict[str, Any]:
    """List API tokens with cursor pagination."""
    limit = parse_limit(event)
    cursor_created_at, cursor_id = parse_created_cursor(query_param(event, "cursor"))

    with Session(get_engine()) as session:
        repo = ApiKeyRepository(session)
        rows = repo.list_newest(
            limit=limit + 1,
            cursor_created_at=cursor_created_at,
            cursor_id=cursor_id,
        )

    has_more = len(rows) > limit
    trimmed = list(rows)[:limit]
    next_cursor = (
        encode_created_cursor(trimmed[-1].created_at, trimmed[-1].id)
        if has_more and trimmed
        else None
    )
    return json_response(
        200,
        {
            "items": [_serialize_api_key(row) for row in trimmed],
            "next_cursor": next_cursor,
        },
        event=event,
    )


def _create_api_key(event: Mapping[str, Any], *, actor_sub: str) -> dict[str, Any]:
    """Create a new API token; the plaintext value is returned once."""
    body = parse_body(event)

    name = validate_string_length(
        body.get("name"), "name", MAX_NAME_LENGTH, required=True
    )
    if name is None:
        raise ValidationError("name is required", field="name")

    scope = _requested_group(body)

    expires_at = _parse_optional_expiry(body.get("expires_at"))
    billing_enabled = _parse_billing_enabled(body.get("billing_enabled"), scope)
    _require_money_confirmation(scope, body.get("confirm_money_change"))
    generated = generate_api_key()

    with Session(get_engine()) as session:
        set_audit_context(session, user_id=actor_sub, request_id=request_id(event))
        repo = ApiKeyRepository(session)
        entity = ApiKey(
            name=name,
            key_prefix=generated.prefix,
            key_hash=generated.key_hash,
            scope=scope,
            billing_enabled=billing_enabled,
            created_by=actor_sub,
            expires_at=expires_at,
        )
        repo.create(entity)
        session.commit()
        session.refresh(entity)
        logger.info(f"Created API token {entity.id} (scope={scope})")

        payload = _serialize_api_key(entity)
        # SECURITY: the plaintext token is only returned in this response and
        # is never stored or logged.
        payload["api_token"] = generated.plaintext
        return json_response(201, payload, event=event)


def _revoke_api_key(
    event: Mapping[str, Any],
    resource_id: str,
    *,
    actor_sub: str,
) -> dict[str, Any]:
    """Revoke an API token (idempotent soft delete)."""
    with Session(get_engine()) as session:
        set_audit_context(session, user_id=actor_sub, request_id=request_id(event))
        repo = ApiKeyRepository(session)
        entity = repo.get_by_id(parse_uuid(resource_id))
        if entity is None:
            raise NotFoundError("api-keys", resource_id)
        repo.revoke(entity)
        session.commit()
        session.refresh(entity)
        logger.info(f"Revoked API token {resource_id}")
        return json_response(200, _serialize_api_key(entity), event=event)


def _update_api_key_group(
    event: Mapping[str, Any],
    resource_id: str,
    *,
    actor_sub: str,
) -> dict[str, Any]:
    """Change a key's group. Money changes require an explicit confirmation."""
    body = parse_body(event)
    group = _requested_group(body)
    with Session(get_engine()) as session:
        set_audit_context(session, user_id=actor_sub, request_id=request_id(event))
        repo = ApiKeyRepository(session)
        entity = repo.get_by_id(parse_uuid(resource_id))
        if entity is None:
            raise NotFoundError("api-keys", resource_id)
        if entity.revoked_at is not None:
            raise ValidationError("Revoked API keys cannot change group", field="group")
        _reject_money_change(str(entity.scope), group, body.get("confirm_money_change"))
        entity.scope = group
        session.commit()
        session.refresh(entity)
        logger.info(f"Updated API token {resource_id} group")
        return json_response(200, _serialize_api_key(entity), event=event)


def _require_money_confirmation(group: str, confirmed: Any) -> None:
    if not (grants_for(group) & MONEY_SCOPE_KEYS):
        return
    if confirmed is True:
        return
    raise ValidationError(
        "This group includes billing access",
        field="confirm_money_change",
    )


def _reject_money_change(current: str, nxt: str, confirmed: Any) -> None:
    if current == nxt:
        return
    before = grants_for(current) & MONEY_SCOPE_KEYS
    after = grants_for(nxt) & MONEY_SCOPE_KEYS
    if before == after:
        return
    if confirmed is True:
        return
    raise ValidationError(
        "This group change changes billing access",
        field="confirm_money_change",
    )


def _requested_group(body: Mapping[str, Any]) -> str:
    raw = body.get("group", body.get("scope"))
    if raw not in ALLOWED_SCOPES:
        raise ValidationError(
            f"group must be one of: {', '.join(ALLOWED_SCOPES)}",
            field="group",
        )
    return str(raw)


def _parse_billing_enabled(value: Any, scope: str) -> bool:
    """Billing stays off unless an admin token opts in."""
    if value is None:
        return False
    if not isinstance(value, bool):
        raise ValidationError(
            "billing_enabled must be a boolean",
            field="billing_enabled",
        )
    if value and scope != SCOPE_ADMIN:
        raise ValidationError(
            "billing_enabled is only allowed when scope is admin",
            field="billing_enabled",
        )
    return value


def _parse_optional_expiry(value: Any) -> datetime | None:
    """Parse an optional expiry timestamp; must be in the future."""
    if value is None or value == "":
        return None
    try:
        parsed = parse_datetime(str(value))
    except ValueError:
        parsed = None
    if parsed is None:
        raise ValidationError(
            "Invalid expires_at format. Use ISO 8601 (e.g. 2027-01-01T00:00:00Z)",
            field="expires_at",
        )
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    if parsed <= datetime.now(UTC):
        raise ValidationError(
            "expires_at must be in the future",
            field="expires_at",
        )
    return parsed


def _serialize_api_key(entity: ApiKey) -> dict[str, Any]:
    """Serialize an API token without its hash."""
    return {
        "id": str(entity.id),
        "name": entity.name,
        "key_prefix": entity.key_prefix,
        "group": entity.scope,
        "scope": entity.scope,
        "billing_enabled": bool(entity.billing_enabled),
        "status": _key_status(entity),
        "created_by": entity.created_by,
        "created_at": _isoformat(entity.created_at),
        "expires_at": _isoformat(entity.expires_at),
        "revoked_at": _isoformat(entity.revoked_at),
        "last_used_at": _isoformat(entity.last_used_at),
    }


def _isoformat(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat()


def _key_status(entity: ApiKey) -> str:
    """Compute the display status of a token."""
    if entity.revoked_at is not None:
        return "revoked"
    expires_at = entity.expires_at
    if expires_at is not None:
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=UTC)
        if expires_at <= datetime.now(UTC):
            return "expired"
    return "active"
