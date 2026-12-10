"""Load the stored type of an asset, organisation, or Meta conversation."""

from __future__ import annotations

import re

from app.db.engine import get_engine
from app.exceptions import ServiceUnavailable
from app.utils.logging import get_logger
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

logger = get_logger(__name__)

_UUID = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)


def stored_types(path: str) -> dict[str, str]:
    """Return the stored discriminator for a route that names one row."""
    if "whatsapp" in path.lower():
        return {}
    if not any(
        piece in path for piece in ("/assets/", "/organizations/", "/conversations/")
    ):
        return {}
    resource_id = next((part for part in path.split("/") if _UUID.match(part)), "")
    if not resource_id:
        return {}
    try:
        with Session(get_engine()) as session:
            return _read(session, path, resource_id)
    except ServiceUnavailable:
        raise
    except (SQLAlchemyError, RuntimeError, OSError) as exc:
        logger.warning("stored_type_unavailable %s", type(exc).__name__)
        raise ServiceUnavailable("Access grants are unavailable") from exc


def _read(session: Session, path: str, resource_id: str) -> dict[str, str]:
    if "/assets/" in path:
        row = session.execute(
            text("SELECT asset_type FROM assets WHERE id = :id"),
            {"id": resource_id},
        ).first()
        return {} if row is None else {"asset_type": str(row[0])}
    if "/organizations/" in path:
        row = session.execute(
            text("SELECT relationship_type FROM organizations WHERE id = :id"),
            {"id": resource_id},
        ).first()
        return {} if row is None else {"relationship_type": str(row[0])}
    if "/conversations/" in path:
        row = session.execute(
            text("SELECT channel FROM meta_conversations WHERE id = :id"),
            {"id": resource_id},
        ).first()
        return {} if row is None else {"channel": str(row[0])}
    return {}
