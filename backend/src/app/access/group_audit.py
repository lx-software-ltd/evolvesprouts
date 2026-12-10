"""Write an application audit row for a Cognito group change.

Cognito does not write audit_log. The row stores subjects and group names.
"""

from __future__ import annotations

from uuid import uuid4

from app.db.audit import AuditService, set_audit_context
from app.utils.logging import get_logger
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

logger = get_logger(__name__)


def record_group_change(
    *,
    actor_sub: str,
    target_sub: str,
    previous_group: str | None,
    next_group: str | None,
    request_id: str,
) -> None:
    """Best-effort audit. A closed database does not fail the Cognito update."""
    if not target_sub:
        return
    try:
        from app.db.engine import get_engine

        with Session(get_engine()) as session:
            set_audit_context(session, user_id=actor_sub, request_id=request_id)
            AuditService(session).log_custom(
                table_name="cognito_user_group",
                record_id=uuid4(),
                action="UPDATE",
                old_values={"sub": target_sub, "group": previous_group},
                new_values={"sub": target_sub, "group": next_group},
                changed_fields=["group"],
            )
            session.commit()
    except (SQLAlchemyError, RuntimeError, OSError) as exc:
        logger.warning("cognito_group_audit_failed %s", type(exc).__name__)
