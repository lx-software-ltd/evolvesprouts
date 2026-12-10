"""Grid reads skip the cache, and saves lock the version."""

from __future__ import annotations

from typing import Any, Self

import pytest
from app.access import grants
from app.exceptions import ConflictError

pytestmark = pytest.mark.access_real


class _Result:
    def __init__(
        self, rows: list[tuple[str, str]], version: tuple[int, ...] | None
    ) -> None:
        self._rows = rows
        self._version = version

    def all(self) -> list[tuple[str, str]]:
        return self._rows

    def first(self) -> tuple[int, ...] | None:
        return self._version

    def scalar(self) -> int:
        return 4


class _Session:
    def __init__(self, statements: list[tuple[str, object]]) -> None:
        self._statements = statements

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_args: object) -> None:
        return None

    def execute(self, statement: object, params: object = None) -> _Result:
        sql = str(statement)
        self._statements.append((sql, params))
        if sql.startswith("UPDATE"):
            version = None if params == {"version": 1} else (2,)
            return _Result([], version)
        if sql.startswith("SELECT group_name"):
            return _Result(
                [("manager", "contacts.view"), ("manager", "files.view")], None
            )
        return _Result([], None)

    def commit(self) -> None:
        return None


def test_grid_payload_ignores_the_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    grants._cache = (10**12, {"manager": {"files.view"}})
    monkeypatch.setattr(grants, "get_engine", lambda: object())
    monkeypatch.setattr(grants, "Session", lambda _engine: _Session([]))
    payload = grants.grid_payload()
    contacts = next(row for row in payload["scopes"] if row["key"] == "contacts.view")
    assert contacts["grants"]["manager"] is True
    assert payload["version"] == 4
    grants._cache = None


def test_save_conflicts_when_the_version_row_is_gone(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(grants, "normalize_editable_grants", lambda raw: raw)
    monkeypatch.setattr(grants, "get_engine", lambda: object())
    monkeypatch.setattr(grants, "Session", lambda _engine: _Session([]))
    monkeypatch.setattr(grants, "set_audit_context", lambda *_a, **_k: None)
    with pytest.raises(ConflictError):
        grants.save_grid(
            {},
            actor_sub="admin",
            request_id="req",
            version=1,
        )


def test_save_writes_only_the_cells_that_changed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    statements: list[tuple[str, object]] = []
    monkeypatch.setattr(grants, "normalize_editable_grants", lambda raw: raw)
    monkeypatch.setattr(grants, "get_engine", lambda: object())
    monkeypatch.setattr(grants, "Session", lambda _engine: _Session(statements))
    monkeypatch.setattr(grants, "set_audit_context", lambda *_a, **_k: None)
    monkeypatch.setattr(grants, "grid_payload", lambda: {"version": 3, "scopes": []})

    class _Audit:
        def __init__(self, _session: object) -> None:
            return None

        def log_custom(self, **_kwargs: Any) -> None:
            return None

    monkeypatch.setattr(grants, "AuditService", _Audit)
    grants.save_grid(
        {
            "contacts.view": {"manager": True, "instructor": False, "user": False},
            "files.view": {"manager": False, "instructor": False, "user": False},
        },
        actor_sub="admin",
        request_id="req",
        version=2,
    )
    rendered = " ".join(f"{text} {params}" for text, params in statements)
    assert "DELETE FROM access_group_scopes" in rendered
    assert "files.view" in rendered
    assert "INSERT INTO access_group_scopes" not in rendered
