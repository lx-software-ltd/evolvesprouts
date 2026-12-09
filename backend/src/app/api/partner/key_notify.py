"""Report a partner-token use. Fail open. An empty function name does nothing."""

from __future__ import annotations

import json
import os
import time
from collections.abc import Callable, Mapping
from typing import Any

from app.utils.logging import get_logger

logger = get_logger(__name__)

Invoke = Callable[[str, dict[str, Any]], None]
_WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
_SKIP_SECONDS = 60.0
_reported_at: dict[tuple[str, str], float] = {}
_client: Any = None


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


def _already_reported(key_id: str, kind: str, now: float | None) -> bool:
    clock = time.monotonic() if now is None else now
    stamp = _reported_at.get((key_id, kind))
    if stamp is not None and clock - stamp < _SKIP_SECONDS:
        return True
    _reported_at[(key_id, kind)] = clock
    if len(_reported_at) > 256:
        cutoff = clock - _SKIP_SECONDS
        for item in [key for key, seen in _reported_at.items() if seen < cutoff]:
            del _reported_at[item]
    return False


def _lambda_client() -> Any:
    global _client
    if _client is None:
        import boto3
        from botocore.config import Config

        # standard mode counts the first call, so max_attempts 1 does not retry.
        _client = boto3.client(
            "lambda",
            config=Config(
                connect_timeout=2,
                read_timeout=2,
                retries={"max_attempts": 1, "mode": "standard"},
            ),
        )
    return _client


def _invoke(function_name: str, payload: dict[str, Any]) -> None:
    _lambda_client().invoke(
        FunctionName=function_name,
        InvocationType="Event",
        Payload=json.dumps(payload).encode("utf-8"),
    )


def _status(response: Mapping[str, Any]) -> int:
    try:
        return int(response.get("statusCode") or 0)
    except (TypeError, ValueError):
        return 0


def _kind(method: str, status: int) -> str:
    if status < 200 or status >= 400:
        return "denied"
    if method in _WRITE_METHODS:
        return "write"
    return "allowed"


def _reason(response: Mapping[str, Any]) -> str:
    body = response.get("body")
    text = ""
    if isinstance(body, str) and body:
        try:
            parsed = json.loads(body)
        except json.JSONDecodeError:
            parsed = None
        if isinstance(parsed, dict):
            text = str(parsed.get("error") or parsed.get("code") or "")
    text = " ".join(text.split())[:80]
    if text:
        return text
    status = _status(response)
    if status == 404:
        return "not_found"
    if status == 403:
        return "forbidden"
    return f"status_{status}"


def report_partner_outcome(
    event: Mapping[str, Any],
    response: dict[str, Any],
    *,
    invoke: Invoke | None = None,
    now: float | None = None,
) -> dict[str, Any]:
    """Report the finished partner response. The response is returned unchanged."""
    path = str(event.get("path") or "")
    if not path.startswith("/v1/partner"):
        return response
    authorizer = event.get("requestContext", {}).get("authorizer", {}) or {}
    if not isinstance(authorizer, Mapping):
        return response
    key_id = "".join(str(authorizer.get("apiKeyId") or "").split())
    function_name = os.environ.get("PARTNER_KEY_NOTIFY_FUNCTION", "").strip()
    if not function_name or not key_id:
        return response
    fields = _fields(event)
    method = str(event.get("httpMethod") or fields["method"])[:16]
    kind = _kind(method, _status(response))
    if _already_reported(key_id, kind, now):
        return response
    payload = {
        "keyId": key_id[:350],
        "scopes": str(authorizer.get("scope") or ""),
        "reason": _reason(response) if kind == "denied" else "",
        "sourceIp": fields["sourceIp"][:80],
        "path": fields["path"][:300],
        "pathClass": "partner",
        "method": method,
        "kind": kind,
        "product": "evolvesprouts",
        "userAgent": fields["userAgent"][:200],
        "requestId": fields["requestId"][:80],
    }
    caller = invoke or _invoke
    try:
        caller(function_name, payload)
    except Exception as exc:  # noqa: BLE001 — a missed report must not fail the request
        logger.warning("partner_key_notify_failed %s", str(exc)[:200])
    return response
