"""A partner token reports its key id and stays quiet when the mailer is unset."""

from __future__ import annotations

import os
from typing import Any

import pytest
from app.api.partner.token_auth import require_api_token
from app.exceptions import AuthenticationError, AuthorizationError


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


def test_allowed_read_reports_the_key(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, Any]] = []
    monkeypatch.setenv("PARTNER_KEY_NOTIFY_FUNCTION", "notify-fn")
    monkeypatch.setattr(
        "app.api.partner.key_notify._invoke",
        lambda name, payload: calls.append(payload),
    )
    token = require_api_token(_event("GET", key_id="key-1"), "GET")
    assert token.api_key_id == "key-1"
    assert calls == [
        {
            "keyId": "key-1",
            "scopes": "user",
            "reason": "",
            "sourceIp": "203.0.113.9",
            "path": "/v1/partner/contacts",
            "pathClass": "partner",
            "method": "GET",
            "kind": "allowed",
            "product": "evolvesprouts",
            "userAgent": "monitor",
            "requestId": "req-1",
        }
    ]


def test_read_only_write_reports_denied(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, Any]] = []
    monkeypatch.setenv("PARTNER_KEY_NOTIFY_FUNCTION", "notify-fn")
    monkeypatch.setattr(
        "app.api.partner.key_notify._invoke",
        lambda name, payload: calls.append(payload),
    )
    with pytest.raises(AuthorizationError, match="Read-only API token"):
        require_api_token(_event("POST", key_id="key-1"), "POST")
    assert calls[0]["kind"] == "denied"
    assert calls[0]["reason"] == "read_only"
    assert "esk_" not in str(calls[0])


def test_unset_function_and_missing_token_do_not_report(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[dict[str, Any]] = []
    monkeypatch.delenv("PARTNER_KEY_NOTIFY_FUNCTION", raising=False)
    monkeypatch.setattr(
        "app.api.partner.key_notify._invoke",
        lambda name, payload: calls.append(payload),
    )
    require_api_token(_event("GET", key_id="key-1"), "GET")
    with pytest.raises(AuthenticationError):
        require_api_token(_event("GET", key_id=None), "GET")
    assert calls == []
    assert os.environ.get("PARTNER_KEY_NOTIFY_FUNCTION", "") == ""
