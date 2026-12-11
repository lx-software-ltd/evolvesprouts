"""Load and save editable group grants. Admin is always the full catalogue."""

from __future__ import annotations

import contextvars
from typing import Any
from uuid import uuid4

from app.access.catalog import (
    ALL_SCOPE_KEYS,
    EDITABLE_GROUPS,
    SCOPES,
    normalize_editable_grants,
)
from app.db.audit import AuditService, set_audit_context
from app.db.engine import get_engine
from app.exceptions import ConflictError, ServiceUnavailable
from app.utils.logging import get_logger
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

logger = get_logger(__name__)

_request_grants: contextvars.ContextVar[dict[str, set[str]] | None] = (
    contextvars.ContextVar("access_grant_rows", default=None)
)


def grants_for(group_name: str) -> frozenset[str]:
    """Scopes held by a group. Admin is the full catalogue. Reads the table."""
    if group_name == "admin":
        return ALL_SCOPE_KEYS
    loaded = _load_editable()
    return frozenset(loaded.get(group_name, ()))


def invalidate_grant_cache() -> None:
    """Drop grant rows cached for this invocation. The next check reads again."""
    _request_grants.set(None)


def grid_payload() -> dict[str, Any]:
    """Grid for the Permissions tab. Reads the table, not the request cache."""
    try:
        with Session(get_engine()) as session:
            rows = session.execute(
                text("SELECT group_name, scope_key FROM access_group_scopes")
            ).all()
            current = session.execute(
                text("SELECT version FROM access_grid_revision WHERE id = 1")
            ).scalar()
    except (SQLAlchemyError, RuntimeError, OSError) as exc:
        logger.warning("access_grid_read_unavailable %s", type(exc).__name__)
        raise ServiceUnavailable("Access grants are unavailable") from exc
    return _render(_rows_to_grants(rows), int(current or 0))


def save_grid(
    raw: dict[str, dict[str, bool]],
    *,
    actor_sub: str,
    request_id: str,
    version: int,
) -> dict[str, Any]:
    """Replace Manager, Instructor, and User ticks. Admin stays the full set."""
    normalized = normalize_editable_grants(raw)
    with Session(get_engine()) as session:
        set_audit_context(session, user_id=actor_sub, request_id=request_id)
        updated = session.execute(
            text(
                "UPDATE access_grid_revision SET version = version + 1 "
                "WHERE id = 1 AND version = :version RETURNING version"
            ),
            {"version": version},
        ).first()
        if updated is None:
            raise ConflictError("Permissions grid was saved by someone else")
        previous = _rows_to_grants(
            session.execute(
                text("SELECT group_name, scope_key FROM access_group_scopes")
            ).all()
        )
        wanted = _sets_from_normalized(normalized)
        for group_name in EDITABLE_GROUPS:
            removed = previous.get(group_name, set()) - wanted[group_name]
            added = wanted[group_name] - previous.get(group_name, set())
            for scope_key in sorted(removed):
                session.execute(
                    text(
                        "DELETE FROM access_group_scopes "
                        "WHERE group_name = :group_name AND scope_key = :scope_key"
                    ),
                    {"group_name": group_name, "scope_key": scope_key},
                )
            for scope_key in sorted(added):
                session.execute(
                    text(
                        "INSERT INTO access_group_scopes (group_name, scope_key) "
                        "VALUES (:group_name, :scope_key)"
                    ),
                    {"group_name": group_name, "scope_key": scope_key},
                )
        AuditService(session).log_custom(
            table_name="access_group_scopes",
            record_id=uuid4(),
            action="UPDATE",
            old_values=_audit_grants(previous),
            new_values=_audit_grants(normalized),
            changed_fields=["group_name", "scope_key"],
        )
        session.commit()
    invalidate_grant_cache()
    return grid_payload()


def _render(loaded: dict[str, set[str]], version: int) -> dict[str, Any]:
    scopes = []
    for scope in SCOPES:
        grants = {
            group: scope.key in loaded.get(group, ()) for group in EDITABLE_GROUPS
        }
        grants["admin"] = True
        scopes.append(
            {
                "key": scope.key,
                "label": scope.label,
                "description": scope.description,
                "door": scope.door,
                "kind": scope.kind,
                "sort_order": scope.sort_order,
                "grants": grants,
            }
        )
    return {"scopes": scopes, "version": version}


def _sets_from_normalized(
    normalized: dict[str, dict[str, bool]],
) -> dict[str, set[str]]:
    wanted: dict[str, set[str]] = {group: set() for group in EDITABLE_GROUPS}
    for scope_key, cell in normalized.items():
        for group in EDITABLE_GROUPS:
            if cell.get(group):
                wanted[group].add(scope_key)
    return wanted


def _load_editable() -> dict[str, set[str]]:
    cached = _request_grants.get()
    if cached is not None:
        return cached
    loaded = _query_editable()
    _request_grants.set(loaded)
    return loaded


def _query_editable() -> dict[str, set[str]]:
    try:
        with Session(get_engine()) as session:
            rows = session.execute(
                text("SELECT group_name, scope_key FROM access_group_scopes")
            ).all()
    except (SQLAlchemyError, RuntimeError, OSError) as exc:
        logger.warning("access_grants_unavailable %s", type(exc).__name__)
        raise ServiceUnavailable("Access grants are unavailable") from exc
    return _rows_to_grants(rows)


def _rows_to_grants(rows: Any) -> dict[str, set[str]]:
    loaded: dict[str, set[str]] = {group: set() for group in EDITABLE_GROUPS}
    for group_name, scope_key in rows:
        loaded.setdefault(str(group_name), set()).add(str(scope_key))
    return loaded


def _audit_grants(grants: dict[str, Any]) -> dict[str, list[str]]:
    rendered: dict[str, list[str]] = {}
    for group in EDITABLE_GROUPS:
        if isinstance(next(iter(grants.values()), None), dict):
            keys = [
                key
                for key, cell in grants.items()
                if isinstance(cell, dict) and cell.get(group)
            ]
        else:
            keys = sorted(grants.get(group, ()))
        rendered[group] = sorted(str(key) for key in keys)
    return rendered
