"""Database before-and-after matrix. Skipped unless TEST_DATABASE_URL is set."""

from __future__ import annotations

from uuid import uuid4

import pytest
from app.access.catalog import MONEY_SCOPE_KEYS
from app.access.gate import enforce, stored_key_group
from app.access.grants import grants_for
from app.db.models.api_key import ApiKey
from app.exceptions import AuthorizationError
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from tests.helpers.db import database_url

pytestmark = pytest.mark.access_real


def _engine_url(url: str) -> str:
    if url.startswith(("postgresql+", "postgres+")):
        return url
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url.removeprefix("postgresql://")
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url.removeprefix("postgres://")
    return url


def _staff(group: str, path: str) -> dict[str, object]:
    return {
        "httpMethod": "GET",
        "path": path,
        "requestContext": {"authorizer": {"userSub": "person", "groups": group}},
    }


def _key(key_id: str, scope: str, path: str) -> dict[str, object]:
    return {
        "httpMethod": "GET",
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


def test_database_access_matrix(monkeypatch: pytest.MonkeyPatch) -> None:
    url = database_url()
    if url is None:
        pytest.skip("TEST_DATABASE_URL not set")
    engine = create_engine(_engine_url(url))
    monkeypatch.setattr("app.db.engine.get_engine", lambda: engine)
    monkeypatch.setattr("app.access.grants.get_engine", lambda: engine)
    billing = "/v1/partner/billing"
    ids = {
        "admin-off": uuid4(),
        "admin-on": uuid4(),
        "manager": uuid4(),
        "instructor": uuid4(),
        "user": uuid4(),
    }
    rows = [
        (ids["admin-off"], "admin", False),
        (ids["admin-on"], "admin", True),
        (ids["manager"], "manager", False),
        (ids["instructor"], "instructor", False),
        (ids["user"], "user", False),
    ]
    try:
        with Session(engine) as session:
            for key_id, scope, billing_enabled in rows:
                session.add(
                    ApiKey(
                        id=key_id,
                        name=f"matrix-{scope}",
                        key_prefix="esk_matrix",
                        key_hash=f"matrix-{key_id}",
                        scope=scope,
                        billing_enabled=billing_enabled,
                    )
                )
            session.commit()

        assert MONEY_SCOPE_KEYS <= grants_for("admin")
        assert "invoices.view" in grants_for("manager")
        assert "invoices.view" in grants_for("instructor")
        assert "invoices.view" not in grants_for("user")
        enforce(_staff("manager", "/v1/admin/billing"), "GET", "/v1/admin/billing")
        enforce(_staff("instructor", "/v1/admin/billing"), "GET", "/v1/admin/billing")
        with pytest.raises(AuthorizationError):
            enforce(_staff("user", "/v1/admin/billing"), "GET", "/v1/admin/billing")

        for name in ("admin-off", "admin-on", "manager", "instructor"):
            key_id = str(ids[name])
            assert stored_key_group(key_id) in {"admin", "manager", "instructor"}
            enforce(_key(key_id, stored_key_group(key_id), billing), "GET", billing)
        user_id = str(ids["user"])
        assert stored_key_group(user_id) == "user"
        with pytest.raises(AuthorizationError):
            enforce(_key(user_id, "user", billing), "GET", billing)
    finally:
        with engine.begin() as connection:
            connection.execute(
                text("DELETE FROM api_keys WHERE key_hash LIKE 'matrix-%'")
            )
        engine.dispose()
