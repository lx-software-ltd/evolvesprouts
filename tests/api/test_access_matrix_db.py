"""Access matrix against the rules at af5ffdf21.

The before column is the API Gateway allow-list plus the handler checks
at that commit. It does not call required_scopes or SEED_GRANTS. Admin
routes admitted admin, manager, and instructor. The Cognito user group
was not in that list, so a User person was denied /v1/admin/*. User asset
routes admitted any signed-in person. Partner routes admitted an API
token. A user token was GET-only. Partner billing also required an admin
token with billing_enabled. PUT /v1/admin/access-scopes did not exist;
the admin authorizer still admitted its allow-list to the catch-all.

The after column is enforce(). Every difference is recorded.

Skipped on PostgreSQL unless TEST_DATABASE_URL is set. The same assertions
also run against SQLite so a machine without Postgres still executes them.
"""

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import pytest
from app.access.gate import enforce, stored_key_group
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

# api-stack.ts at af5ffdf21: ALLOWED_GROUPS was admin, manager, instructor.
_ADMIN_GROUPS = frozenset({"admin", "manager", "instructor"})
# api_keys.scope at af5ffdf21 was admin or user.
_KEY_SCOPES = frozenset({"admin", "user"})

# before, after. before is the af5ffdf21 decision. after is enforce().
_DIFFERENCES = (
    ("manager-person", "PUT", "/v1/admin/access-scopes", True, False),
    ("instructor-person", "PUT", "/v1/admin/access-scopes", True, False),
    ("user-person", "GET", "/v1/admin/assets", False, True),
    ("user-person", "GET", "/v1/admin/contacts", False, True),
    ("admin-off", "GET", "/v1/partner/billing/invoices", False, True),
    ("admin-off", "POST", "/v1/partner/billing/invoices", False, True),
    ("admin-off", "POST", "/v1/partner/billing/payments", False, True),
    ("admin-off", "POST", "/v1/partner/billing/allocations", False, True),
)


def _engine_url(url: str) -> str:
    if url.startswith(("postgresql+", "postgres+")):
        return url
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url.removeprefix("postgresql://")
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url.removeprefix("postgres://")
    return url


def _before(
    kind: str,
    group: str,
    method: str,
    path: str,
    *,
    billing_enabled: bool,
) -> bool:
    """Authorization at af5ffdf21: authorizer allow-list, then handler checks."""
    if path.startswith("/v1/user/assets"):
        return kind == "person"
    if path.startswith("/v1/admin/"):
        return kind == "person" and group in _ADMIN_GROUPS
    if path.startswith("/v1/partner/"):
        if kind != "key" or group not in _KEY_SCOPES:
            return False
        if group == "user" and method != "GET":
            return False
        if "/billing" in path:
            return group == "admin" and billing_enabled
        return True
    return False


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

    changed: list[tuple[str, str, str, bool, bool]] = []
    covered: set[tuple[str, str, str]] = set()
    for name, kind, group, billing_enabled in _callers():
        for method, path in _ROUTES:
            partner = path.startswith("/v1/partner/")
            if (kind == "key") != partner:
                continue
            before = _before(
                "person" if kind == "person" else kind,
                group,
                method,
                path,
                billing_enabled=billing_enabled,
            )
            covered.add((name, method, path))
            if kind == "key":
                event = _key(str(ids[name]), group, method, path)
                assert stored_key_group(str(ids[name])) == group
            elif kind == "anonymous":
                event = _person("", method, path, signed_in=False)
            else:
                event = _person(group, method, path, signed_in=True)
            after = _allowed(event, method, path)
            if before != after:
                changed.append((name, method, path, before, after))
            if name == "admin-person" and path == "/v1/admin/assets":
                assert before and after
            if name == "instructor-person" and (method, path) == (
                "GET",
                "/v1/admin/assets",
            ):
                assert before and after
            if name == "user-person" and (method, path) == ("GET", "/v1/admin/assets"):
                assert before is False
                assert after is True
            if name == "member" and path == "/v1/user/assets" and method == "GET":
                assert before and after
            if name == "anonymous" and path == "/v1/user/assets":
                assert not before and not after
            if name == "user-key" and path == "/v1/partner/whatsapp/conversations":
                assert before and after
            if name == "user-key" and method == "POST":
                assert not before and not after

    assert tuple(changed) == _DIFFERENCES
    for name, pairs in _NON_BILLING.items():
        for method, path in pairs:
            assert (name, method, path) in covered
    for staff in ("admin", "manager", "instructor"):
        for method, path in _MONEY_WRITES:
            if path.startswith("/v1/admin/"):
                assert _before("person", staff, method, path, billing_enabled=False)
    assert not _before(
        "person", "user", "POST", "/v1/admin/billing/payments", billing_enabled=False
    )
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


def test_before_column_does_not_use_the_new_gate() -> None:
    source = Path(__file__).read_text()
    start = source.index("def _before(")
    end = source.index("\ndef _person(")
    body = source[start:end]
    assert "required_scopes" not in body
    assert "SEED_GRANTS" not in body
    assert "enforce(" not in body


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
