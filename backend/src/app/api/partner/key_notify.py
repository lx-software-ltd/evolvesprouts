"""Report a partner-token use. Fail open. An empty function name does nothing."""

from __future__ import annotations

import json
import os
from collections.abc import Callable, Mapping
from typing import Any

from app.utils.logging import get_logger

logger = get_logger(__name__)

Invoke = Callable[[str, dict[str, Any]], None]


def _fields(event: Mapping[str, Any]) -> dict[str, str]:
    request = event.get("requestContext")
    request = request if isinstance(request, Mapping) else {}
    http = request.get("http")
    http = http if isinstance(http, Mapping) else {}
    identity = request.get("identity")
    identity = identity if isinstance(identity, Mapping) else {}
    return {
        "method": str(http.get("method") or event.get("httpMethod") or ""),
        "path": str(http.get("path") or event.get("path") or ""),
        "sourceIp": str(http.get("sourceIp") or identity.get("sourceIp") or ""),
        "userAgent": str(http.get("userAgent") or identity.get("userAgent") or ""),
        "requestId": str(request.get("requestId") or ""),
    }


def _invoke(function_name: str, payload: dict[str, Any]) -> None:
    import boto3
    from botocore.config import Config

    boto3.client(
        "lambda",
        config=Config(
            connect_timeout=2,
            read_timeout=2,
            retries={"max_attempts": 1},
        ),
    ).invoke(
        FunctionName=function_name,
        InvocationType="Event",
        Payload=json.dumps(payload).encode("utf-8"),
    )


def report_token_use(
    event: Mapping[str, Any],
    key_id: str,
    scope: str,
    method: str,
    *,
    invoke: Invoke | None = None,
) -> None:
    """Queue one use. A read-only write is reported as denied."""
    function_name = os.environ.get("PARTNER_KEY_NOTIFY_FUNCTION", "").strip()
    cleaned = "".join(str(key_id or "").split())
    if not function_name or not cleaned:
        return
    denied = scope == "user" and method != "GET"
    fields = _fields(event)
    payload = {
        "keyId": cleaned[:350],
        "scopes": scope,
        "reason": "read_only" if denied else "",
        "sourceIp": fields["sourceIp"][:80],
        "path": fields["path"][:300],
        "pathClass": "partner",
        "method": method[:16],
        "kind": "denied" if denied else ("write" if method != "GET" else "allowed"),
        "product": "evolvesprouts",
        "userAgent": fields["userAgent"][:200],
        "requestId": fields["requestId"][:80],
    }
    caller = invoke or _invoke
    try:
        caller(function_name, payload)
    except Exception as exc:  # noqa: BLE001 — a missed report must not fail the request
        logger.warning("partner_key_notify_failed %s", str(exc)[:200])
