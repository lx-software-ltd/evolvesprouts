"""Replay partner billing writes that send the same Idempotency-Key."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Mapping
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.engine import get_engine
from app.db.models.partner_billing_idempotency import PartnerBillingIdempotency
from app.exceptions import AppError, ConflictError, ValidationError

_MAX_KEY_LENGTH = 200
_MUTATING_METHODS = frozenset({"POST", "PATCH", "DELETE"})


class _Replay(Exception):
    """Stored API Gateway response for a repeated write."""

    def __init__(self, response: dict[str, Any]) -> None:
        super().__init__("idempotent replay")
        self.response = response


def apply_idempotency(
    event: Mapping[str, Any],
    *,
    api_key_id: str,
    method: str,
    path: str,
    invoke: Callable[[], dict[str, Any]],
) -> dict[str, Any]:
    """Run ``invoke``, or return the stored response for a repeated write."""
    if method not in _MUTATING_METHODS:
        return invoke()
    key = idempotency_key(event)
    digest = request_digest(method, path, event.get("body") or "")
    try:
        claim(api_key_id, key, digest)
    except _Replay as replay:
        return replay.response
    try:
        response = invoke()
    except AppError as exc:
        complete(api_key_id, key, exc.status_code, json.dumps(exc.to_dict()))
        raise
    except Exception:
        abandon(api_key_id, key)
        raise
    body = response.get("body")
    stored = body if isinstance(body, str) else ""
    complete(api_key_id, key, int(response["statusCode"]), stored)
    return response


def idempotency_key(event: Mapping[str, Any]) -> str:
    """Return the required ``Idempotency-Key`` header."""
    headers = event.get("headers") or {}
    raw = ""
    if isinstance(headers, Mapping):
        for name, value in headers.items():
            if str(name).lower() == "idempotency-key" and isinstance(value, str):
                raw = value.strip()
                break
    if not raw or len(raw) > _MAX_KEY_LENGTH or any(char.isspace() for char in raw):
        raise ValidationError(
            "Idempotency-Key is required on partner billing writes",
            field="Idempotency-Key",
        )
    return raw


def request_digest(method: str, path: str, body: object) -> str:
    """Hash the method, path, and body so a reused key cannot change the request."""
    payload = body if isinstance(body, str) else ""
    return hashlib.sha256(f"{method}\n{path}\n{payload}".encode()).hexdigest()


def claim(api_key_id: str, key: str, request_hash: str) -> None:
    """Reserve ``key``, or raise ``_Replay`` when the same request already finished."""
    key_id = UUID(api_key_id)
    with Session(get_engine()) as session:
        existing = _find(session, key_id, key)
        if existing is not None:
            raise _Replay(_response_for_existing(existing, request_hash))
        session.add(
            PartnerBillingIdempotency(
                api_key_id=key_id,
                idempotency_key=key,
                request_hash=request_hash,
            )
        )
        try:
            session.commit()
        except IntegrityError:
            session.rollback()
            raced = _find(session, key_id, key)
            if raced is None:
                raise
            raise _Replay(_response_for_existing(raced, request_hash)) from None


def complete(api_key_id: str, key: str, status_code: int, body: str) -> None:
    """Store the terminal response for a claimed key."""
    with Session(get_engine()) as session:
        row = _find(session, UUID(api_key_id), key)
        if row is None:
            return
        row.response_status = status_code
        row.response_body = body
        session.commit()


def abandon(api_key_id: str, key: str) -> None:
    """Drop a claim when the write failed before a response existed."""
    with Session(get_engine()) as session:
        row = _find(session, UUID(api_key_id), key)
        if row is None or row.response_status is not None:
            return
        session.delete(row)
        session.commit()


def _find(
    session: Session, api_key_id: UUID, key: str
) -> PartnerBillingIdempotency | None:
    return session.scalar(
        select(PartnerBillingIdempotency).where(
            PartnerBillingIdempotency.api_key_id == api_key_id,
            PartnerBillingIdempotency.idempotency_key == key,
        )
    )


def _response_for_existing(
    row: PartnerBillingIdempotency, request_hash: str
) -> dict[str, Any]:
    if row.request_hash != request_hash:
        raise ConflictError(
            "idempotency_key_reused",
            field="Idempotency-Key",
        )
    if row.response_status is None:
        raise ConflictError(
            "idempotency_request_in_progress",
            field="Idempotency-Key",
        )
    return {
        "statusCode": row.response_status,
        "headers": {"Content-Type": "application/json"},
        "body": row.response_body or "",
    }
