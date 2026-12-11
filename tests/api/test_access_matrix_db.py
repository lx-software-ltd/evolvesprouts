"""Before-and-after access matrix.

The before column is the phase-2 result recorded from main: staff follow
the seed, and partner billing still requires billing_enabled. The after
column is enforce(). The only accepted difference is an admin key with
billing_enabled false, which now includes partner billing. The grid covers
an Admin person, one write for each money scope, and one non-billing read
and write for each group.

Skipped on PostgreSQL unless TEST_DATABASE_URL is set. The same assertions
also run against SQLite so a machine without Postgres still executes them.
"""

from __future__ import annotations

from uuid import uuid4

import pytest
from app.access.catalog import ACCESS_SENTINEL, ALL_SCOPE_KEYS, SEED_GRANTS
from app.access.gate import enforce, stored_key_group
from app.access.registry import AUTHENTICATED, required_scopes
from app.db.models.api_key import ApiKey
from app.exceptions import AuthenticationError, AuthorizationError
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from tests.helpers.access_db import sqlite_access_engine
from tests.helpers.db import database_url

pytestmark = pytest.mark.access_real

_ROUTES = (
    ("GET", "/v1/admin/assets"),
    ("POST", "/v1/admin/assets"),
    ("GET", "/v1/admin/contacts"),
    ("POST", "/v1/admin/contacts"),
    ("GET", "/v1/admin/billing/invoices"),
    ("POST", "/v1/admin/billing/invoices"),
    ("POST", "/v1/admin/billing/payments"),
    ("POST", "/v1/admin/billing/allocations"),
    ("PUT", "/v1/admin/access-scopes"),
    ("GET", "/v1/user/assets"),
    ("GET", "/v1/partner/guides"),
    ("GET", "/v1/partner/whatsapp/conversations"),
    ("GET", "/v1/partner/meta/conversations"),
    ("POST", "/v1/partner/contacts"),
    ("GET", "/v1/partner/billing/invoices"),
    ("POST", "/v1/partner/billing/invoices"),
    ("POST", "/v1/partner/billing/payments"),
    ("POST", "/v1/partner/billing/allocations"),
)

# One non-billing read and write for each group, and one write for each money scope.
_NON_BILLING = {
    "admin-person": (("GET", "/v1/admin/contacts"), ("POST", "/v1/admin/contacts")),
    "manager-person": (("GET", "/v1/admin/contacts"), ("POST", "/v1/admin/contacts")),
    "instructor-person": (
        ("GET", "/v1/admin/contacts"),
        ("POST", "/v1/admin/contacts"),
    ),
    "user-person": (("GET", "/v1/admin/contacts"), ("POST", "/v1/admin/contacts")),
    "admin-off": (("GET", "/v1/partner/guides"), ("POST", "/v1/partner/contacts")),
    "admin-on": (("GET", "/v1/partner/guides"), ("POST", "/v1/partner/contacts")),
    "user-key": (("GET", "/v1/partner/guides"), ("POST", "/v1/partner/contacts")),
}
_MONEY_WRITES = (
    ("POST", "/v1/admin/billing/invoices"),
    ("POST", "/v1/admin/billing/payments"),
    ("POST", "/v1/admin/billing/allocations"),
    ("POST", "/v1/partner/billing/invoices"),
    ("POST", "/v1/partner/billing/payments"),
    ("POST", "/v1/partner/billing/allocations"),
)

# Phase-2 results recorded from main: staff follow the seed, and partner
# billing still requires billing_enabled. The only later change is an admin
# key with billing_enabled false, which now includes partner billing.
_BEFORE_FROM_MAIN: dict[tuple[str, str, str], bool] = {
    ("admin-person", "GET", "/v1/admin/assets"): True,
    ("admin-person", "POST", "/v1/admin/assets"): True,
    ("admin-person", "GET", "/v1/admin/contacts"): True,
    ("admin-person", "POST", "/v1/admin/contacts"): True,
    ("admin-person", "GET", "/v1/admin/billing/invoices"): True,
    ("admin-person", "POST", "/v1/admin/billing/invoices"): True,
    ("admin-person", "POST", "/v1/admin/billing/payments"): True,
    ("admin-person", "POST", "/v1/admin/billing/allocations"): True,
    ("admin-person", "PUT", "/v1/admin/access-scopes"): True,
    ("admin-person", "GET", "/v1/user/assets"): True,
    ("manager-person", "GET", "/v1/admin/assets"): True,
    ("manager-person", "POST", "/v1/admin/assets"): True,
    ("manager-person", "GET", "/v1/admin/contacts"): True,
    ("manager-person", "POST", "/v1/admin/contacts"): True,
    ("manager-person", "GET", "/v1/admin/billing/invoices"): True,
    ("manager-person", "POST", "/v1/admin/billing/invoices"): True,
    ("manager-person", "POST", "/v1/admin/billing/payments"): True,
    ("manager-person", "POST", "/v1/admin/billing/allocations"): True,
    ("manager-person", "PUT", "/v1/admin/access-scopes"): False,
    ("manager-person", "GET", "/v1/user/assets"): True,
    ("instructor-person", "GET", "/v1/admin/assets"): True,
    ("instructor-person", "POST", "/v1/admin/assets"): True,
    ("instructor-person", "GET", "/v1/admin/contacts"): True,
    ("instructor-person", "POST", "/v1/admin/contacts"): True,
    ("instructor-person", "GET", "/v1/admin/billing/invoices"): True,
    ("instructor-person", "POST", "/v1/admin/billing/invoices"): True,
    ("instructor-person", "POST", "/v1/admin/billing/payments"): True,
    ("instructor-person", "POST", "/v1/admin/billing/allocations"): True,
    ("instructor-person", "PUT", "/v1/admin/access-scopes"): False,
    ("instructor-person", "GET", "/v1/user/assets"): True,
    ("user-person", "GET", "/v1/admin/assets"): True,
    ("user-person", "POST", "/v1/admin/assets"): False,
    ("user-person", "GET", "/v1/admin/contacts"): True,
    ("user-person", "POST", "/v1/admin/contacts"): False,
    ("user-person", "GET", "/v1/admin/billing/invoices"): False,
    ("user-person", "POST", "/v1/admin/billing/invoices"): False,
    ("user-person", "POST", "/v1/admin/billing/payments"): False,
    ("user-person", "POST", "/v1/admin/billing/allocations"): False,
    ("user-person", "PUT", "/v1/admin/access-scopes"): False,
    ("user-person", "GET", "/v1/user/assets"): True,
    ("member", "GET", "/v1/admin/assets"): False,
    ("member", "POST", "/v1/admin/assets"): False,
    ("member", "GET", "/v1/admin/contacts"): False,
    ("member", "POST", "/v1/admin/contacts"): False,
    ("member", "GET", "/v1/admin/billing/invoices"): False,
    ("member", "POST", "/v1/admin/billing/invoices"): False,
    ("member", "POST", "/v1/admin/billing/payments"): False,
    ("member", "POST", "/v1/admin/billing/allocations"): False,
    ("member", "PUT", "/v1/admin/access-scopes"): False,
    ("member", "GET", "/v1/user/assets"): True,
    ("anonymous", "GET", "/v1/admin/assets"): False,
    ("anonymous", "POST", "/v1/admin/assets"): False,
    ("anonymous", "GET", "/v1/admin/contacts"): False,
    ("anonymous", "POST", "/v1/admin/contacts"): False,
    ("anonymous", "GET", "/v1/admin/billing/invoices"): False,
    ("anonymous", "POST", "/v1/admin/billing/invoices"): False,
    ("anonymous", "POST", "/v1/admin/billing/payments"): False,
    ("anonymous", "POST", "/v1/admin/billing/allocations"): False,
    ("anonymous", "PUT", "/v1/admin/access-scopes"): False,
    ("anonymous", "GET", "/v1/user/assets"): False,
    ("admin-off", "GET", "/v1/partner/guides"): True,
    ("admin-off", "GET", "/v1/partner/whatsapp/conversations"): True,
    ("admin-off", "GET", "/v1/partner/meta/conversations"): True,
    ("admin-off", "POST", "/v1/partner/contacts"): True,
    ("admin-off", "GET", "/v1/partner/billing/invoices"): False,
    ("admin-off", "POST", "/v1/partner/billing/invoices"): False,
    ("admin-off", "POST", "/v1/partner/billing/payments"): False,
    ("admin-off", "POST", "/v1/partner/billing/allocations"): False,
    ("admin-on", "GET", "/v1/partner/guides"): True,
    ("admin-on", "GET", "/v1/partner/whatsapp/conversations"): True,
    ("admin-on", "GET", "/v1/partner/meta/conversations"): True,
    ("admin-on", "POST", "/v1/partner/contacts"): True,
    ("admin-on", "GET", "/v1/partner/billing/invoices"): True,
    ("admin-on", "POST", "/v1/partner/billing/invoices"): True,
    ("admin-on", "POST", "/v1/partner/billing/payments"): True,
    ("admin-on", "POST", "/v1/partner/billing/allocations"): True,
    ("user-key", "GET", "/v1/partner/guides"): True,
    ("user-key", "GET", "/v1/partner/whatsapp/conversations"): True,
    ("user-key", "GET", "/v1/partner/meta/conversations"): True,
    ("user-key", "POST", "/v1/partner/contacts"): False,
    ("user-key", "GET", "/v1/partner/billing/invoices"): False,
    ("user-key", "POST", "/v1/partner/billing/invoices"): False,
    ("user-key", "POST", "/v1/partner/billing/payments"): False,
    ("user-key", "POST", "/v1/partner/billing/allocations"): False,
}


def _engine_url(url: str) -> str:
    if url.startswith(("postgresql+", "postgres+")):
        return url
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url.removeprefix("postgresql://")
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url.removeprefix("postgres://")
    return url


def _legacy(
    kind: str,
    group: str,
    method: str,
    path: str,
    *,
    billing_enabled: bool,
) -> bool:
    """Phase-2 decision, including billing_enabled on partner billing."""
    if path.startswith("/v1/user/assets"):
        return kind == "person"
    if kind == "key" and not path.startswith("/v1/partner/"):
        return False
    if kind == "person" and path.startswith("/v1/partner/"):
        return False
    if kind == "key" and group == "user" and method != "GET":
        return False
    if (
        "/billing" in path
        and path.startswith("/v1/partner/")
        and not (group == "admin" and billing_enabled)
    ):
        return False
    needed = required_scopes(path, method)
    if needed in {None, AUTHENTICATED}:
        return kind == "person" or needed is None
    if needed == ():
        return False
    if ACCESS_SENTINEL in needed:
        return kind == "person" and group == "admin"
    held = ALL_SCOPE_KEYS if group == "admin" else SEED_GRANTS.get(group, frozenset())
    return any(scope in held for scope in needed)


def _person(
    group: str, method: str, path: str, *, signed_in: bool
) -> dict[str, object]:
    authorizer: dict[str, str] = {}
    if signed_in:
        authorizer = {"userSub": f"person-{group or 'member'}", "groups": group}
    return {
        "httpMethod": method,
        "path": path,
        "requestContext": {"authorizer": authorizer},
    }


def _key(key_id: str, scope: str, method: str, path: str) -> dict[str, object]:
    return {
        "httpMethod": method,
        "path": path,
        "requestContext": {
            "authorizer": {
                "userSub": f"api-key:{key_id}",
                "groups": "",
                "apiKeyId": key_id,
                "scope": scope,
            }
        },
    }


def _allowed(event: dict[str, object], method: str, path: str) -> bool:
    try:
        enforce(event, method, path)
    except (AuthenticationError, AuthorizationError):
        return False
    return True


def _callers() -> tuple[tuple[str, str, str, bool], ...]:
    return (
        ("admin-person", "person", "admin", False),
        ("manager-person", "person", "manager", False),
        ("instructor-person", "person", "instructor", False),
        ("user-person", "person", "user", False),
        ("member", "person", "", False),
        ("anonymous", "anonymous", "", False),
        ("admin-off", "key", "admin", False),
        ("admin-on", "key", "admin", True),
        ("user-key", "key", "user", False),
    )


def _run_matrix(engine: Engine) -> None:
    ids = {
        "admin-off": uuid4(),
        "admin-on": uuid4(),
        "user-key": uuid4(),
    }
    with Session(engine) as session:
        session.add(
            ApiKey(
                id=ids["admin-off"],
                name="matrix-admin-off",
                key_prefix="esk_matrix",
                key_hash=f"matrix-{ids['admin-off']}",
                scope="admin",
                billing_enabled=False,
            )
        )
        session.add(
            ApiKey(
                id=ids["admin-on"],
                name="matrix-admin-on",
                key_prefix="esk_matrix",
                key_hash=f"matrix-{ids['admin-on']}",
                scope="admin",
                billing_enabled=True,
            )
        )
        session.add(
            ApiKey(
                id=ids["user-key"],
                name="matrix-user",
                key_prefix="esk_matrix",
                key_hash=f"matrix-{ids['user-key']}",
                scope="user",
                billing_enabled=False,
            )
        )
        session.commit()

    widened: list[tuple[str, str, str]] = []
    for name, kind, group, billing_enabled in _callers():
        for method, path in _ROUTES:
            partner = path.startswith("/v1/partner/")
            if (kind == "key") != partner:
                continue
            before = _legacy(
                "person" if kind == "person" else kind,
                group,
                method,
                path,
                billing_enabled=billing_enabled,
            )
            assert before is _BEFORE_FROM_MAIN[(name, method, path)]
            if kind == "key":
                event = _key(str(ids[name]), group, method, path)
                assert stored_key_group(str(ids[name])) == group
            elif kind == "anonymous":
                event = _person("", method, path, signed_in=False)
            else:
                event = _person(group, method, path, signed_in=True)
            after = _allowed(event, method, path)
            if before != after:
                widened.append((name, method, path))
            else:
                assert after is before
            if name == "admin-person" and path == "/v1/admin/assets":
                assert before and after
            if name == "instructor-person" and (method, path) == (
                "GET",
                "/v1/admin/assets",
            ):
                assert before and after
            if name == "member" and path == "/v1/user/assets" and method == "GET":
                assert before and after
            if name == "anonymous" and path == "/v1/user/assets":
                assert not before and not after
            if name == "user-key" and path == "/v1/partner/whatsapp/conversations":
                assert before and after
            if name == "user-key" and method == "POST":
                assert not before and not after

    assert widened == [
        ("admin-off", "GET", "/v1/partner/billing/invoices"),
        ("admin-off", "POST", "/v1/partner/billing/invoices"),
        ("admin-off", "POST", "/v1/partner/billing/payments"),
        ("admin-off", "POST", "/v1/partner/billing/allocations"),
    ]
    for name, pairs in _NON_BILLING.items():
        for method, path in pairs:
            assert (name, method, path) in _BEFORE_FROM_MAIN
    for name in ("admin-person", "manager-person", "instructor-person"):
        for method, path in _MONEY_WRITES:
            if path.startswith("/v1/admin/"):
                assert _BEFORE_FROM_MAIN[(name, method, path)] is True
    admin_key = str(ids["admin-off"])
    assert not _allowed(
        _key(admin_key, "admin", "GET", "/v1/admin/assets"), "GET", "/v1/admin/assets"
    )
    assert not _allowed(
        _person("admin", "GET", "/v1/partner/billing/invoices", signed_in=True),
        "GET",
        "/v1/partner/billing/invoices",
    )


def _bind(monkeypatch: pytest.MonkeyPatch, engine: Engine) -> None:
    monkeypatch.setattr("app.db.engine.get_engine", lambda: engine)
    monkeypatch.setattr("app.access.grants.get_engine", lambda: engine)
    monkeypatch.setattr("app.access.gate._key_engine", lambda: engine)


def test_access_matrix_on_sqlite(monkeypatch: pytest.MonkeyPatch) -> None:
    engine = sqlite_access_engine()
    _bind(monkeypatch, engine)
    try:
        _run_matrix(engine)
    finally:
        engine.dispose()


def test_database_access_matrix(monkeypatch: pytest.MonkeyPatch) -> None:
    url = database_url()
    if url is None:
        pytest.skip("TEST_DATABASE_URL not set")
    engine = create_engine(_engine_url(url))
    _bind(monkeypatch, engine)
    try:
        _run_matrix(engine)
    finally:
        with engine.begin() as connection:
            connection.execute(
                text("DELETE FROM api_keys WHERE key_hash LIKE 'matrix-%'")
            )
        engine.dispose()
