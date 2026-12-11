"""Scope catalogue, route coverage, and the before/after access matrix."""

from __future__ import annotations

from typing import Any, Self
from uuid import uuid4

import pytest
from app.access.catalog import (
    ALL_SCOPE_KEYS,
    SEED_GRANTS,
    effective_group,
    normalize_editable_grants,
)
from app.access.gate import enforce
from app.access.group_audit import record_group_change
from app.access.registry import required_scopes
from app.api.admin import _CANONICAL_ROUTES
from app.exceptions import AuthorizationError


def _event(
    path: str,
    method: str = "GET",
    *,
    groups: list[str] | None = None,
    scope: str | None = None,
) -> dict[str, Any]:
    authorizer: dict[str, str] = {"userSub": "actor-sub"}
    if groups is not None:
        authorizer["groups"] = ",".join(groups)
    if scope is not None:
        from app.access.gate import _key_engine

        from tests.helpers.access_db import insert_key

        key_id = str(uuid4())
        authorizer["scope"] = scope
        authorizer["apiKeyId"] = key_id
        authorizer["userSub"] = f"api-key:{key_id}"
        insert_key(_key_engine(), key_id, scope)
    return {
        "httpMethod": method,
        "path": path,
        "requestContext": {"authorizer": authorizer},
    }


def test_seed_matrix_matches_the_agreed_groups() -> None:
    assert "invoices.view" in SEED_GRANTS["manager"]
    assert "invoices.edit" in SEED_GRANTS["instructor"]
    assert "files.all" not in SEED_GRANTS["instructor"]
    assert "invoices.view" not in SEED_GRANTS["user"]
    assert "contacts.view" in SEED_GRANTS["user"]
    assert SEED_GRANTS["manager"] == ALL_SCOPE_KEYS
    assert "admin" not in SEED_GRANTS


def test_hierarchy_and_unknown_names() -> None:
    assert effective_group(["instructor", "Google"]) == "instructor"
    assert effective_group(["user", "manager"]) == "manager"
    assert effective_group(["Google"]) is None
    with pytest.raises(ValueError, match="contacts.edit manager must include"):
        normalize_editable_grants(
            {
                "contacts.view": {"user": True, "manager": True, "instructor": False},
                "contacts.edit": {"user": True, "manager": False, "instructor": False},
            }
        )
    with pytest.raises(ValueError, match="admin column is fixed"):
        normalize_editable_grants({"contacts.view": {"admin": False}})


def test_every_protected_route_maps_to_a_scope() -> None:
    from app.access.partner_routes import partner_route_known

    for path, _exact, _handler in _CANONICAL_ROUTES:
        protected = path.startswith(("/v1/admin", "/v1/partner", "/v1/user"))
        for method in ("GET", "POST", "DELETE"):
            decision = required_scopes(path, method)
            if path.startswith("/v1/partner/") and not partner_route_known(path):
                assert decision == (), path
            elif protected:
                assert decision, (path, method)
            else:
                assert decision is None, path


def test_one_request_reuses_grant_and_key_reads(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.access import gate, grants

    grant_reads = {"n": 0}
    key_reads = {"n": 0}

    def grants_once() -> dict[str, set[str]]:
        grant_reads["n"] += 1
        return {"manager": {"contacts.view"}}

    def key_once(_key_id: str) -> str:
        key_reads["n"] += 1
        return "manager"

    monkeypatch.setattr(grants, "_query_editable", grants_once)
    monkeypatch.setattr(gate, "_read_stored_key", key_once)
    gate.begin_access_reads()
    assert "contacts.view" in grants.grants_for("manager")
    grants.grants_for("manager")
    assert gate.stored_key_group("same-key") == "manager"
    gate.stored_key_group("same-key")
    assert grant_reads["n"] == 1
    assert key_reads["n"] == 1
    gate.begin_access_reads()
    grants.grants_for("manager")
    gate.stored_key_group("same-key")
    assert grant_reads["n"] == 2
    assert key_reads["n"] == 2


def test_unmapped_staff_route_is_denied() -> None:
    assert required_scopes("/v1/admin/not-registered", "GET") == ()
    with pytest.raises(AuthorizationError, match="not granted"):
        enforce(
            _event("/v1/admin/not-registered", groups=["admin"]),
            "GET",
            "/v1/admin/not-registered",
        )


def test_access_matrix_for_people_and_keys() -> None:
    enforce(
        _event("/v1/admin/contacts", groups=["manager"]), "GET", "/v1/admin/contacts"
    )
    enforce(
        _event("/v1/admin/assets", groups=["instructor"]),
        "GET",
        "/v1/admin/assets",
    )
    with pytest.raises(AuthorizationError, match="Admin access"):
        enforce(
            _event("/v1/admin/cognito-users", groups=["manager"]),
            "GET",
            "/v1/admin/cognito-users",
        )
    enforce(
        _event("/v1/partner/contacts", scope="user"),
        "GET",
        "/v1/partner/contacts",
    )
    with pytest.raises(AuthorizationError, match="Read-only"):
        enforce(
            _event("/v1/partner/contacts", method="POST", scope="user"),
            "POST",
            "/v1/partner/contacts",
        )
    with pytest.raises(AuthorizationError, match="Missing scope"):
        enforce(
            _event("/v1/partner/billing/invoices", scope="user"),
            "GET",
            "/v1/partner/billing/invoices",
        )
    enforce(
        _event("/v1/partner/billing/invoices", scope="admin"),
        "GET",
        "/v1/partner/billing/invoices",
    )
    enforce(
        _event("/v1/user/assets", groups=[]),
        "GET",
        "/v1/user/assets",
    )


def test_group_change_audit_omits_email_and_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: dict[str, Any] = {}

    class _Session:
        def __enter__(self) -> Self:
            return self

        def __exit__(self, *_args: object) -> bool:
            return False

        def commit(self) -> None:
            return None

    class _Audit:
        def __init__(self, _session: object) -> None:
            return None

        def log_custom(self, **kwargs: object) -> None:
            seen.update(kwargs)

    monkeypatch.setattr("app.access.group_audit.Session", lambda _engine: _Session())
    monkeypatch.setattr("app.access.group_audit.get_engine", lambda: object())
    monkeypatch.setattr("app.access.group_audit.AuditService", _Audit)
    monkeypatch.setattr(
        "app.access.group_audit.set_audit_context", lambda *_a, **_k: None
    )
    record_group_change(
        actor_sub="actor-sub",
        target_sub="target-sub",
        previous_group="manager",
        next_group="instructor",
        request_id="req-1",
    )
    payload = str(seen)
    assert "target-sub" in payload
    assert "@" not in payload
    assert "esk_" not in payload
    assert "token" not in payload
