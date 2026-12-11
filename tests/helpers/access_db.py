"""SQLite stand-in and key rows for the real scope gate."""

from __future__ import annotations

import contextvars
from uuid import UUID, uuid4

from app.access.catalog import SEED_GRANTS
from app.db.models.api_key import ApiKey
from sqlalchemy import create_engine, event, text
from sqlalchemy.dialects import sqlite
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateTable

_NOTED: contextvars.ContextVar[list[str] | None] = contextvars.ContextVar(
    "access_test_keys", default=None
)


def begin_key_cleanup() -> None:
    """Start recording key ids inserted for this test."""
    _NOTED.set([])


def sqlite_access_engine() -> Engine:
    """Schema the gate reads when the process has no DATABASE_URL."""
    engine = create_engine("sqlite://")

    @event.listens_for(engine, "connect")
    def _functions(dbapi_connection, _record) -> None:  # type: ignore[no-untyped-def]
        dbapi_connection.create_function("now", 0, lambda: "2026-01-01T00:00:00+00:00")
        dbapi_connection.create_function("gen_random_uuid", 0, lambda: str(uuid4()))

    # SQLite treats a UUID column as numeric and corrupts a digit-only id.
    ddl = str(CreateTable(ApiKey.__table__).compile(dialect=sqlite.dialect()))
    ddl = ddl.replace("\tid UUID ", "\tid TEXT ", 1)
    with engine.begin() as connection:
        connection.execute(text(ddl))
    with engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE access_group_scopes ("
                "group_name TEXT NOT NULL, "
                "scope_key TEXT NOT NULL, "
                "PRIMARY KEY (group_name, scope_key))"
            )
        )
        connection.execute(
            text(
                "CREATE TABLE access_grid_revision ("
                "id INTEGER PRIMARY KEY, "
                "version INTEGER NOT NULL)"
            )
        )
        connection.execute(
            text("INSERT INTO access_grid_revision (id, version) VALUES (1, 1)")
        )
        connection.execute(text("CREATE TABLE assets (id TEXT, asset_type TEXT)"))
        connection.execute(
            text("CREATE TABLE organizations (id TEXT, relationship_type TEXT)")
        )
        connection.execute(
            text("CREATE TABLE meta_conversations (id TEXT, channel TEXT)")
        )
        for group_name, scopes in SEED_GRANTS.items():
            for scope_key in scopes:
                connection.execute(
                    text(
                        "INSERT INTO access_group_scopes (group_name, scope_key) "
                        "VALUES (:group_name, :scope_key)"
                    ),
                    {"group_name": group_name, "scope_key": scope_key},
                )
    return engine


def insert_key(engine: Engine, key_id: str, scope: str) -> None:
    """Insert a key when it is missing. An existing row keeps its scope."""
    try:
        parsed = UUID(str(key_id))
    except ValueError:
        return
    with Session(engine) as session:
        if session.get(ApiKey, parsed) is not None:
            return
        session.add(
            ApiKey(
                id=parsed,
                name="unit-access",
                key_prefix="esk_unit",
                key_hash=f"unit-access-{parsed}",
                scope=scope,
                billing_enabled=False,
            )
        )
        session.commit()
    noted = _NOTED.get()
    if noted is not None:
        noted.append(str(parsed))


def delete_noted_keys(engine: Engine) -> None:
    """Remove keys this test inserted."""
    noted = _NOTED.get() or []
    if not noted:
        return
    with engine.begin() as connection:
        for key_id in noted:
            connection.execute(
                text(
                    "DELETE FROM api_keys WHERE id = :id "
                    "AND key_hash LIKE 'unit-access-%'"
                ),
                {"id": key_id},
            )
