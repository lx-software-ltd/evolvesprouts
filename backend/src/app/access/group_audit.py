"""Write an application audit row for a Cognito group change.

Cognito does not write audit_log. The row stores subjects and group names.
"""

from __future__ import annotations

from collections.abc import Callable
from uuid import uuid4

from app.db.audit import AuditService, set_audit_context
from app.db.engine import get_engine
from app.exceptions import AppError, ServiceUnavailable
from app.services.aws_proxy import AwsProxyError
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
    revert: Callable[[], None] | None = None,
) -> None:
    """Audit a real group change. A closed database rolls the group back.

    When the rollback itself fails, the group may still be the new one and
    nothing was audited. That case logs the target and both groups, then
    returns 503 chained from the rollback error.
    """
    if not target_sub or previous_group == next_group:
        return
    try:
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
        if revert is not None:
            try:
                revert()
            except (AppError, AwsProxyError, OSError, RuntimeError) as rollback_error:
                logger.error(
                    "access_integrity group_change_rollback_failed "
                    "target_sub=%s previous_group=%s next_group=%s error=%s",
                    target_sub,
                    previous_group,
                    next_group,
                    type(rollback_error).__name__,
                )
                raise ServiceUnavailable(
                    "The group change was not recorded and could not be undone"
                ) from rollback_error
        raise ServiceUnavailable("Could not record the group change") from exc
