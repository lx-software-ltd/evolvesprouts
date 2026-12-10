"""Stored asset types decide files versus guides. Both body aliases count."""

from __future__ import annotations

import json
from typing import Any

import pytest
from app.access.gate import enforce
from app.access.stored import stored_types
from app.exceptions import AuthorizationError

pytestmark = pytest.mark.access_real

_DOC = "11111111-1111-4111-8111-111111111111"


def _event(
    method: str, path: str, body: dict[str, Any] | None = None
) -> dict[str, Any]:
    event: dict[str, Any] = {
        "httpMethod": method,
        "path": path,
        "requestContext": {"authorizer": {"userSub": "actor", "groups": "instructor"}},
    }
    if body is not None:
        event["body"] = json.dumps(body)
    return event


def _hold(scopes: set[str]) -> Any:
    def _grants(_group: str) -> frozenset[str]:
        return frozenset(scopes)

    return _grants


def test_guides_only_cannot_touch_a_stored_document(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "app.access.gate.stored_types", lambda _path: {"asset_type": "document"}
    )
    monkeypatch.setattr(
        "app.access.gate.grants_for", _hold({"guides.view", "guides.edit"})
    )
    path = f"/v1/admin/assets/{_DOC}"
    for method in ("GET", "PATCH", "DELETE"):
        with pytest.raises(AuthorizationError, match="Missing scope"):
            enforce(
                _event(method, path, {} if method == "PATCH" else None), method, path
            )


def test_guides_only_cannot_create_an_untyped_asset(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.access.gate.stored_types", lambda _path: {})
    monkeypatch.setattr(
        "app.access.gate.grants_for", _hold({"guides.view", "guides.edit"})
    )
    path = "/v1/admin/assets"
    with pytest.raises(AuthorizationError, match="Missing scope"):
        enforce(_event("POST", path, {}), "POST", path)


def test_files_only_cannot_reclassify_with_either_alias(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "app.access.gate.stored_types", lambda _path: {"asset_type": "document"}
    )
    monkeypatch.setattr(
        "app.access.gate.grants_for", _hold({"files.view", "files.edit"})
    )
    path = f"/v1/admin/assets/{_DOC}"
    for body in ({"assetType": "guide"}, {"asset_type": "guide"}):
        with pytest.raises(AuthorizationError, match="Missing scope"):
            enforce(_event("PATCH", path, body), "PATCH", path)


def test_files_only_can_patch_a_document(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.access.gate.stored_types", lambda _path: {"asset_type": "document"}
    )
    monkeypatch.setattr(
        "app.access.gate.grants_for", _hold({"files.view", "files.edit"})
    )
    path = f"/v1/admin/assets/{_DOC}"
    enforce(_event("PATCH", path, {"file_name": "notes.pdf"}), "PATCH", path)


def test_whatsapp_paths_do_not_read_stored_types(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _down() -> object:
        raise AssertionError("stored type lookup")

    monkeypatch.setattr("app.access.stored.get_engine", _down)
    path = f"/v1/partner/whatsapp/conversations/{_DOC}"
    assert stored_types(path) == {}
