"""Meta hub signature check shared by the Messenger and WhatsApp webhooks."""

from __future__ import annotations

import base64
import hashlib
import hmac

from app.api.meta_hub_signature import is_hub_signature_valid, raw_body_bytes

_SECRET = "app-secret"


def _sign(body: bytes, secret: str = _SECRET) -> str:
    digest = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def test_hub_signature_accepts_sha256_of_the_raw_body() -> None:
    raw = b'{"object":"page"}'
    event = {"headers": {"X-Hub-Signature-256": _sign(raw)}, "body": raw.decode()}
    assert is_hub_signature_valid(
        event, raw_body=raw_body_bytes(event), app_secret=_SECRET
    )


def test_hub_signature_rejects_a_different_secret() -> None:
    raw = b'{"object":"page"}'
    event = {"headers": {"x-hub-signature-256": _sign(raw)}, "body": raw.decode()}
    assert not is_hub_signature_valid(
        event, raw_body=raw_body_bytes(event), app_secret="other-secret"
    )


def test_hub_signature_rejects_a_missing_prefix_and_a_short_digest() -> None:
    unsigned = {"headers": {"X-Hub-Signature-256": "deadbeef"}, "body": "{}"}
    short = {"headers": {"X-Hub-Signature-256": "sha256=ab"}, "body": "{}"}
    assert not is_hub_signature_valid(
        unsigned, raw_body=raw_body_bytes(unsigned), app_secret=_SECRET
    )
    assert not is_hub_signature_valid(
        short, raw_body=raw_body_bytes(short), app_secret=_SECRET
    )


def test_hub_signature_uses_the_first_matching_header() -> None:
    raw = b'{"ok":true}'
    event = {
        "headers": {
            "X-Hub-Signature-256": _sign(raw),
            "x-hub-signature-256": _sign(b"other"),
        },
        "body": raw.decode(),
    }
    assert is_hub_signature_valid(
        event, raw_body=raw_body_bytes(event), app_secret=_SECRET
    )


def test_raw_body_signs_decoded_base64_not_the_encoded_text() -> None:
    raw = b'{"ok":true}'
    encoded = base64.b64encode(raw).decode("ascii")
    event = {
        "isBase64Encoded": True,
        "body": encoded,
        "headers": {"X-Hub-Signature-256": _sign(raw)},
    }
    decoded = raw_body_bytes(event)
    assert decoded == raw
    assert is_hub_signature_valid(event, raw_body=decoded, app_secret=_SECRET)
    event["headers"] = {"X-Hub-Signature-256": _sign(encoded.encode("utf-8"))}
    assert not is_hub_signature_valid(
        event, raw_body=raw_body_bytes(event), app_secret=_SECRET
    )


def test_raw_body_invalid_base64_and_missing_body_are_empty() -> None:
    assert raw_body_bytes({"isBase64Encoded": True, "body": "not base64!!"}) == b""
    assert raw_body_bytes({"body": None}) == b""
    assert raw_body_bytes({}) == b""
    assert raw_body_bytes({"body": b"already-bytes"}) == b"already-bytes"
