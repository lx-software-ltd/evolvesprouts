"""Load and save editable group grants. Admin is always the full catalogue."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

from app.access.catalog import (
    ALL_SCOPE_KEYS,
    EDITABLE_GROUPS,
    SCOPES,
    SEED_GRANTS,
    normalize_editable_grants,
)
from app.db.audit import AuditService, set_audit_context
from app.db.engine import get_engine
from app.utils.logging import get_logger
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

logger = get_logger(__name__)


def grants_for(group_name: str) -> frozenset[str]:
    """Scopes held by a group. Admin is the full catalogue."""
    if group_name == "admin":
        return ALL_SCOPE_KEYS
    loaded = _load_editable()
    return frozenset(loaded.get(group_name, ()))


def grid_payload() -> dict[str, Any]:
    """Grid for the Permissions tab. The Admin column is filled in code."""
    loaded = _load_editable()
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
    return {"scopes": scopes}


def save_grid(
    raw: dict[str, dict[str, bool]],
    *,
    actor_sub: str,
    request_id: str,
) -> dict[str, Any]:
    """Replace Manager, Instructor, and User ticks. Admin stays the full set."""
    normalized = normalize_editable_grants(raw)
    with Session(get_engine()) as session:
        set_audit_context(session, user_id=actor_sub, request_id=request_id)
        session.execute(text("DELETE FROM access_group_scopes"))
        for group_name in EDITABLE_GROUPS:
            for scope in SCOPES:
                if not normalized[scope.key][group_name]:
                    continue
                session.execute(
                    text(
                        "INSERT INTO access_group_scopes (group_name, scope_key) "
                        "VALUES (:group_name, :scope_key)"
                    ),
                    {"group_name": group_name, "scope_key": scope.key},
                )
        AuditService(session).log_custom(
            table_name="access_group_scopes",
            record_id=uuid4(),
            action="UPDATE",
            new_values={"groups": sorted(EDITABLE_GROUPS)},
            changed_fields=["group_name", "scope_key"],
        )
        session.commit()
    return grid_payload()


def _load_editable() -> dict[str, set[str]]:
    try:
        with Session(get_engine()) as session:
            rows = session.execute(
                text("SELECT group_name, scope_key FROM access_group_scopes")
            ).all()
    except (SQLAlchemyError, RuntimeError, OSError) as exc:
        logger.warning("access_grants_unavailable %s", type(exc).__name__)
        return {group: set(keys) for group, keys in SEED_GRANTS.items()}
    if not rows:
        return {group: set(keys) for group, keys in SEED_GRANTS.items()}
    loaded: dict[str, set[str]] = {group: set() for group in EDITABLE_GROUPS}
    for group_name, scope_key in rows:
        loaded.setdefault(str(group_name), set()).add(str(scope_key))
    return loaded
