"""Production access paths deny when the database is empty, down, or the key is gone."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Self
from uuid import uuid4

import pytest
import yaml
from app.access.catalog import SCOPES, SEED_GRANTS
from app.access.gate import stored_key_group
from app.access.grants import grants_for
from app.access.registry import required_scopes
from app.exceptions import AuthorizationError, ServiceUnavailable


@pytest.mark.access_fail_closed
def test_database_error_does_not_restore_the_seed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _down() -> object:
        raise RuntimeError("database down")

    monkeypatch.setattr("app.access.grants.get_engine", _down)
    with pytest.raises(ServiceUnavailable):
        grants_for("instructor")


@pytest.mark.access_fail_closed
def test_empty_grant_table_grants_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    class _Rows:
        def all(self) -> list[object]:
            return []

    class _Session:
        def __enter__(self) -> Self:
            return self

        def __exit__(self, *_args: object) -> None:
            return None

        def execute(self, *_args: object, **_kwargs: object) -> _Rows:
            return _Rows()

    monkeypatch.setattr("app.access.grants.get_engine", lambda: object())
    monkeypatch.setattr("app.access.grants.Session", lambda _engine: _Session())
    assert grants_for("instructor") == frozenset()
    assert "expenses.edit" not in grants_for("instructor")


@pytest.mark.access_fail_closed
def test_unreadable_key_is_denied(monkeypatch: pytest.MonkeyPatch) -> None:
    def _down() -> object:
        raise RuntimeError("database down")

    monkeypatch.setattr("app.db.engine.get_engine", _down)
    with pytest.raises(AuthorizationError, match="not valid"):
        stored_key_group(str(uuid4()))


@pytest.mark.access_fail_closed
def test_missing_and_expired_keys_are_denied(monkeypatch: pytest.MonkeyPatch) -> None:
    class _Row:
        revoked_at = None
        expires_at = datetime.now(UTC) - timedelta(minutes=1)
        scope = "admin"

    class _Session:
        def __enter__(self) -> Self:
            return self

        def __exit__(self, *_args: object) -> None:
            return None

        def get(self, _model: object, _key: object) -> None:
            return None

    monkeypatch.setattr("app.db.engine.get_engine", lambda: object())
    monkeypatch.setattr("app.access.gate.Session", lambda _engine: _Session())
    with pytest.raises(AuthorizationError, match="revoked"):
        stored_key_group(str(uuid4()))

    class _Expired(_Session):
        def get(self, _model: object, _key: object) -> _Row:
            return _Row()

    monkeypatch.setattr("app.access.gate.Session", lambda _engine: _Expired())
    with pytest.raises(AuthorizationError, match="expired"):
        stored_key_group(str(uuid4()))


def test_migration_literals_match_the_catalogue() -> None:
    import importlib.util
    from pathlib import Path

    path = (
        Path(__file__).resolve().parents[2]
        / "backend/db/alembic/versions/0094_access_scopes.py"
    )
    spec = importlib.util.spec_from_file_location("migration_0094", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert [row[0] for row in module._SCOPES] == [scope.key for scope in SCOPES]
    seeded = {group: set() for group in SEED_GRANTS}
    for group_name, scope_key in module._GRANTS:
        seeded[group_name].add(scope_key)
    assert seeded == {group: set(keys) for group, keys in SEED_GRANTS.items()}
    source = path.read_text()
    assert "app.access" not in source
    assert "scope = 'user'" in source


def test_openapi_routes_resolve_to_a_scope() -> None:
    root = __import__("pathlib").Path(__file__).resolve().parents[2]
    for name in ("admin.yaml", "partner.yaml"):
        document = yaml.safe_load((root / "docs/api" / name).read_text())
        for path, item in document["paths"].items():
            if not path.startswith(("/v1/admin", "/v1/partner", "/v1/user")):
                continue
            for method in item:
                if method not in {"get", "post", "put", "patch", "delete"}:
                    continue
                decision = required_scopes(path, method.upper())
                assert decision, (path, method)
    assert required_scopes("/v1/user/assets", "GET")


def test_partner_route_table_matches_the_spec() -> None:
    from app.access.partner_routes import PARTNER_ROUTE_TEMPLATES, partner_route_known
    from app.api.partner.billing import route_exists as billing_exists
    from app.api.partner.contacts import route_exists as contacts_exists
    from app.api.partner.instances import route_exists as instances_exists
    from app.api.partner.services import route_exists as services_exists
    from app.api.partner.whatsapp_conversations import (
        route_exists as whatsapp_exists,
    )

    root = __import__("pathlib").Path(__file__).resolve().parents[2]
    document = yaml.safe_load((root / "docs/api/partner.yaml").read_text())
    spec_paths = {path for path in document["paths"] if path.startswith("/v1/partner/")}
    assert spec_paths == set(PARTNER_ROUTE_TEMPLATES)
    for template in PARTNER_ROUTE_TEMPLATES:
        sample = (
            template.replace("{note_id}", "note")
            .replace("{member_id}", "member")
            .replace("{instance_id}", "instance")
            .replace("{id}", "abc")
        )
        assert partner_route_known(sample), template
    assert partner_route_known("/v1/partner/billing/invoices")
    assert not partner_route_known("/v1/partner/billing/nope")
    assert not partner_route_known("/v1/partner/whatsapp/nope")
    assert not partner_route_known("/v1/partner/billing/invoices/abc/nope")
    assert billing_exists("/v1/partner/billing/invoices/abc/pdf")
    assert not billing_exists("/v1/partner/billing/nope")
    assert not billing_exists("/v1/partner/billing/invoices/abc/nope")
    assert contacts_exists("/v1/partner/contacts/abc/notes")
    assert not contacts_exists("/v1/partner/whatsapp/nope")
    assert whatsapp_exists("/v1/partner/whatsapp/conversations/abc/messages")
    assert not whatsapp_exists("/v1/partner/whatsapp/nope")
    assert services_exists("/v1/partner/services/abc")
    assert services_exists("/v1/partner/services/abc/instances")
    assert instances_exists("/v1/partner/services/abc/instances")
    assert not instances_exists("/v1/partner/services/abc")
    assert required_scopes("/v1/partner/billing/nope", "GET") == ()
    admin = yaml.safe_load((root / "docs/api/admin.yaml").read_text())
    access = admin["paths"]["/v1/admin/access-scopes"]["put"]["responses"]
    assert "409" in access


def test_sqlite_access_tables_match_migration_0094() -> None:
    import re
    from pathlib import Path

    from sqlalchemy import text

    from tests.helpers.access_db import sqlite_access_engine

    root = Path(__file__).resolve().parents[2]
    source = (root / "backend/db/alembic/versions/0094_access_scopes.py").read_text()

    def columns(table: str) -> list[str]:
        start = source.index(f'op.create_table(\n        "{table}",')
        next_table = source.find("op.create_table(", start + 1)
        block = source[start : next_table if next_table != -1 else len(source)]
        return re.findall(r'sa\.Column\(\s*"([^"]+)"', block)

    engine = sqlite_access_engine()
    with engine.connect() as connection:
        grants = connection.execute(
            text("PRAGMA table_info(access_group_scopes)")
        ).all()
        revision = connection.execute(
            text("PRAGMA table_info(access_grid_revision)")
        ).all()
        version = connection.execute(
            text("SELECT version FROM access_grid_revision WHERE id = 1")
        ).scalar()
    assert [row[1] for row in grants] == columns("access_group_scopes")
    assert {row[1] for row in grants if row[5]} == {"group_name", "scope_key"}
    assert [row[1] for row in revision] == columns("access_grid_revision")
    assert version == 1
    engine.dispose()
