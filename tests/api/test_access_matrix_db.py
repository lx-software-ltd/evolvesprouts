"""Before-and-after access matrix.

The before column is the phase-2 rule: staff follow the seed, and partner
billing still requires billing_enabled. The after column is enforce(). The
only accepted difference is an admin key with billing_enabled false, which
now includes partner billing.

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
    ("GET", "/v1/admin/billing/invoices"),
    ("POST", "/v1/admin/billing/invoices"),
    ("PUT", "/v1/admin/access-scopes"),
    ("GET", "/v1/user/assets"),
    ("GET", "/v1/partner/whatsapp/conversations"),
    ("GET", "/v1/partner/meta/conversations"),
    ("POST", "/v1/partner/contacts"),
    ("GET", "/v1/partner/billing/invoices"),
    ("POST", "/v1/partner/billing/invoices"),
)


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
    ]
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
