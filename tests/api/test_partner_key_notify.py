"""A partner token reports its key id from the finished response."""

from __future__ import annotations

import json
import os
from typing import Any

import pytest
from app.api.partner.key_notify import _reported_at, report_partner_outcome
from app.api.partner.token_auth import require_api_token
from app.exceptions import AuthenticationError, AuthorizationError

_USER_KEY = "00000000-0000-4000-8000-000000000001"
_ADMIN_KEY = "00000000-0000-4000-8000-000000000002"


@pytest.fixture(autouse=True)
def _clear_reports() -> None:
    _reported_at.clear()


def _event(method: str, *, key_id: str | None, scope: str = "user") -> dict[str, Any]:
    authorizer: dict[str, str] = {}
    if key_id is not None:
        authorizer = {"apiKeyId": key_id, "scope": scope}
    return {
        "httpMethod": method,
        "path": "/v1/partner/contacts",
        "requestContext": {
            "requestId": "req-1",
            "identity": {"sourceIp": "203.0.113.9", "userAgent": "monitor"},
            "authorizer": authorizer,
        },
    }


def _response(status: int, error: str = "") -> dict[str, Any]:
    body = {"error": error} if error else {"ok": True}
    return {"statusCode": status, "body": json.dumps(body)}


def test_allowed_read_and_write_use_the_status(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, Any]] = []
    monkeypatch.setenv("PARTNER_KEY_NOTIFY_FUNCTION", "notify-fn")
    monkeypatch.setattr(
        "app.api.partner.key_notify._invoke",
        lambda name, payload: calls.append(payload),
    )
    report_partner_outcome(_event("GET", key_id="key-1"), _response(200), now=0)
    report_partner_outcome(
        _event("POST", key_id="key-1", scope="admin"),
        _response(200),
        now=0,
    )
    assert calls[0]["kind"] == "allowed"
    assert calls[0]["product"] == "evolvesprouts"
    assert calls[0]["sourceIp"] == "203.0.113.9"
    assert calls[1]["kind"] == "write"
    assert calls[1]["scopes"] == "admin"
    assert "esk_" not in str(calls)


def test_same_kind_waits_a_minute(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    monkeypatch.setenv("PARTNER_KEY_NOTIFY_FUNCTION", "notify-fn")
    monkeypatch.setattr(
        "app.api.partner.key_notify._invoke",
        lambda name, payload: calls.append(payload["kind"]),
    )
    event = _event("GET", key_id="key-1")
    report_partner_outcome(event, _response(200), now=0)
    report_partner_outcome(event, _response(200), now=30)
    report_partner_outcome(event, _response(404, "Not found"), now=30)
    report_partner_outcome(event, _response(200), now=61)
    assert calls == ["allowed", "denied", "allowed"]


def test_unknown_partner_path_still_checks_the_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.api.partner import token_auth

    reads = {"n": 0}
    real = token_auth.stored_key_group

    def counted(key_id: str) -> str:
        reads["n"] += 1
        return real(key_id)

    monkeypatch.setattr(token_auth, "stored_key_group", counted)
    unknown = _event("GET", key_id=_ADMIN_KEY, scope="admin") | {
        "path": "/v1/partner/billing/nope"
    }
    with pytest.raises(AuthorizationError, match="not granted"):
        require_api_token(unknown, "GET")
    assert reads["n"] == 1
    monkeypatch.setenv("PARTNER_TOKEN_WRITES_ENABLED", "false")
    denied = _event("POST", key_id=_USER_KEY) | {"path": "/v1/partner/billing/nope"}
    with pytest.raises(AuthorizationError, match="writes are disabled"):
        require_api_token(denied, "POST")


def test_token_gate_does_not_report(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, Any]] = []
    monkeypatch.setenv("PARTNER_KEY_NOTIFY_FUNCTION", "notify-fn")
    monkeypatch.setattr(
        "app.api.partner.key_notify._invoke",
        lambda name, payload: calls.append(payload),
    )
    require_api_token(_event("GET", key_id=_USER_KEY), "GET")
    with pytest.raises(AuthorizationError, match="Read-only API token"):
        require_api_token(_event("POST", key_id=_USER_KEY), "POST")
    assert calls == []


def test_handler_reports_the_finished_denial(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, Any]] = []
    monkeypatch.setenv("PARTNER_KEY_NOTIFY_FUNCTION", "notify-fn")
    monkeypatch.setattr(
        "app.api.partner.key_notify._invoke",
        lambda name, payload: calls.append(payload),
    )
    from app.api.admin import lambda_handler

    missing = lambda_handler(
        _event("GET", key_id="key-missing") | {"path": "/v1/partner/no-such"}, None
    )
    readonly = lambda_handler(_event("POST", key_id=_USER_KEY), None)
    billing = lambda_handler(
        _event("POST", key_id=_ADMIN_KEY, scope="admin")
        | {"path": "/v1/partner/billing/payments"},
        None,
    )
    assert missing["statusCode"] == 404
    assert readonly["statusCode"] == 403
    assert billing["statusCode"] == 400
    assert calls[0]["kind"] == "denied"
    assert calls[0]["reason"] == "Not found"
    assert calls[1]["reason"] == "Read-only API token"
    assert "Idempotency-Key" in calls[2]["reason"]


def test_unset_function_and_missing_token_do_not_report(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[dict[str, Any]] = []
    monkeypatch.delenv("PARTNER_KEY_NOTIFY_FUNCTION", raising=False)
    monkeypatch.setattr(
        "app.api.partner.key_notify._invoke",
        lambda name, payload: calls.append(payload),
    )
    report_partner_outcome(_event("GET", key_id="key-1"), _response(200))
    with pytest.raises(AuthenticationError):
        require_api_token(_event("GET", key_id=None), "GET")
    assert calls == []
    assert os.environ.get("PARTNER_KEY_NOTIFY_FUNCTION", "") == ""
