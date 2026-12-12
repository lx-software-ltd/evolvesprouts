"""X-Hub-Signature-256 check shared by the Meta and WhatsApp webhooks."""

from __future__ import annotations

import base64
import hashlib
import hmac
from collections.abc import Mapping
from typing import Any

_SIGNATURE_HEADER = "x-hub-signature-256"
_SIGNATURE_PREFIX = "sha256="


def raw_body_bytes(event: Mapping[str, Any]) -> bytes:
    """Return the bytes the hub signature is computed over."""
    raw_body = event.get("body")
    if raw_body is None:
        return b""
    if event.get("isBase64Encoded"):
        try:
            return base64.b64decode(raw_body)
        except (ValueError, TypeError):
            return b""
    if isinstance(raw_body, bytes):
        return raw_body
    return str(raw_body).encode("utf-8")


def is_hub_signature_valid(
    event: Mapping[str, Any],
    *,
    raw_body: bytes,
    app_secret: str,
) -> bool:
    """Return whether ``X-Hub-Signature-256`` matches HMAC-SHA256 of ``raw_body``.

    The header name match is case-insensitive and the first match wins. A
    digest of a different length is rejected before ``compare_digest``.
    """
    headers = event.get("headers") or {}
    provided = ""
    for name, value in headers.items():
        if isinstance(name, str) and name.lower() == _SIGNATURE_HEADER:
            provided = str(value or "")
            break
    if not provided.startswith(_SIGNATURE_PREFIX):
        return False
    expected = hmac.new(
        app_secret.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()
    received = provided[len(_SIGNATURE_PREFIX) :]
    if len(received) != len(expected):
        return False
    return hmac.compare_digest(received, expected)
