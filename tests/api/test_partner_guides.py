"""Partner tokens list, retrieve, and add website guides."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest
from app.api.admin import lambda_handler
from app.api.partner import guides as partner_guides
from app.db.models.enums import AssetType, AssetVisibility
from app.exceptions import NotFoundError
from app.utils import json_response
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError


def _event(
    api_gateway_event: Any,
    method: str,
    path: str,
    *,
    scope: str = "admin",
    body: str | None = None,
    api_key_id: str | None = None,
    query_params: dict[str, str] | None = None,
) -> dict[str, Any]:
    key_id = api_key_id or str(uuid4())
    headers = {"Content-Type": "application/json"} if body is not None else None
    return api_gateway_event(
        method=method,
        path=path,
        body=body,
        headers=headers,
        query_params=query_params,
        authorizer_context={
            "apiKeyId": key_id,
            "scope": scope,
            "userSub": f"api-key:{key_id}",
        },
    )


def _guide(**overrides: object) -> SimpleNamespace:
    guide_id = overrides.pop("id", uuid4())
    values: dict[str, object] = {
        "id": guide_id,
        "asset_type": AssetType.GUIDE,
        "visibility": AssetVisibility.PUBLIC,
        "asset_tags": [
            SimpleNamespace(tag=SimpleNamespace(name="client_document")),
        ],
        "title": "Patience",
    }
    values.update(overrides)
    return SimpleNamespace(**values)


class _Repo:
    def __init__(self, guide: object) -> None:
        self.guide = guide

    def get_with_asset_tags(self, asset_id: object) -> object:
        if self.guide is None or getattr(self.guide, "id", None) != asset_id:
            return None
        return self.guide


def _patch_repo(monkeypatch: pytest.MonkeyPatch, repo: _Repo) -> None:
    monkeypatch.setattr(partner_guides, "AssetRepository", lambda _session: repo)
    monkeypatch.setattr(partner_guides, "Session", lambda _engine: _Session())
    monkeypatch.setattr(partner_guides, "get_engine", lambda: object())
    monkeypatch.setattr(
        partner_guides,
        "serialize_asset",
        lambda asset: {"id": str(asset.id), "title": asset.title},
    )


class _Session:
    def __enter__(self) -> _Session:
        return self

    def __exit__(self, *_args: object) -> bool:
        return False


def test_list_query_selects_public_client_guides() -> None:
    captured: dict[str, object] = {}

    class _Result:
        def scalars(self) -> _Result:
            return self

        def all(self) -> list[object]:
            return []

    class _RecordingSession:
        def execute(self, statement: object) -> _Result:
            compiled = statement.compile(dialect=postgresql.dialect())  # type: ignore[attr-defined]
            captured["params"] = set(compiled.params.values())
            return _Result()

    partner_guides.list_website_guide_rows(
        _RecordingSession(),  # type: ignore[arg-type]
        limit=5,
        cursor=None,
        language="en",
    )
    assert captured["params"] >= {AssetType.GUIDE, "client_document", "en"}


def test_user_token_cannot_add_a_guide(api_gateway_event: Any) -> None:
    response = lambda_handler(
        _event(
            api_gateway_event,
            "POST",
            "/v1/partner/guides",
            scope="user",
            body='{"title":"Patience","file_name":"patience.pdf"}',
        ),
        None,
    )
    assert response["statusCode"] == 403
    assert "Read-only API token" in response["body"]


def test_user_token_lists_website_guides(
    api_gateway_event: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    guide = _guide()
    seen: dict[str, object] = {}

    def _rows(
        _session: object, *, limit: int, cursor: object, language: str | None
    ) -> list[object]:
        seen["limit"] = limit
        seen["cursor"] = cursor
        seen["language"] = language
        return [guide]

    monkeypatch.setattr(partner_guides, "list_website_guide_rows", _rows)
    monkeypatch.setattr(partner_guides, "Session", lambda _engine: _Session())
    monkeypatch.setattr(partner_guides, "get_engine", lambda: object())
    monkeypatch.setattr(
        partner_guides,
        "serialize_asset",
        lambda asset: {"id": str(asset.id), "title": asset.title},
    )
    response = lambda_handler(
        _event(
            api_gateway_event,
            "GET",
            "/v1/partner/guides",
            scope="user",
            query_params={"language": "en"},
        ),
        None,
    )
    assert response["statusCode"] == 200
    assert json.loads(response["body"])["items"] == [
        {"id": str(guide.id), "title": "Patience"}
    ]
    assert seen == {"limit": 26, "cursor": None, "language": "en"}


def test_get_hides_assets_that_are_not_website_guides(
    api_gateway_event: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    guide = _guide(visibility=AssetVisibility.RESTRICTED)
    _patch_repo(monkeypatch, _Repo(guide))
    response = lambda_handler(
        _event(
            api_gateway_event,
            "GET",
            f"/v1/partner/guides/{guide.id}",
            scope="user",
        ),
        None,
    )
    assert response["statusCode"] == 404


def test_get_returns_a_website_guide(
    api_gateway_event: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    guide = _guide()
    _patch_repo(monkeypatch, _Repo(guide))
    response = lambda_handler(
        _event(api_gateway_event, "GET", f"/v1/partner/guides/{guide.id}"),
        None,
    )
    assert response["statusCode"] == 200
    assert json.loads(response["body"])["asset"]["title"] == "Patience"


def test_admin_create_forces_a_public_client_guide(
    api_gateway_event: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    key_id = str(uuid4())
    seen: dict[str, object] = {}

    def _create(event: Any, created_by: str) -> dict[str, Any]:
        seen["body"] = json.loads(event["body"])
        seen["actor"] = created_by
        return json_response(
            201,
            {"asset": {"id": "new"}, "upload_url": "https://uploads.example.com/guide"},
            event=event,
        )

    monkeypatch.setattr(partner_guides, "_create_asset", _create)
    response = lambda_handler(
        _event(
            api_gateway_event,
            "POST",
            "/v1/partner/guides",
            api_key_id=key_id,
            body=json.dumps(
                {
                    "title": "Patience",
                    "file_name": "patience.pdf",
                    "asset_type": "document",
                    "visibility": "restricted",
                }
            ),
        ),
        None,
    )
    assert response["statusCode"] == 201
    assert seen["actor"] == f"api-key:{key_id}"
    body = seen["body"]
    assert isinstance(body, dict)
    assert body["title"] == "Patience"
    assert body["asset_type"] == "guide"
    assert body["visibility"] == "public"
    assert body["client_tag"] == "client_document"


def test_duplicate_resource_key_is_a_conflict(
    api_gateway_event: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    def _create(_event: Any, _created_by: str) -> dict[str, Any]:
        raise IntegrityError(
            "INSERT",
            {},
            Exception("assets_resource_key_unique_idx"),
        )

    monkeypatch.setattr(partner_guides, "_create_asset", _create)
    response = lambda_handler(
        _event(
            api_gateway_event,
            "POST",
            "/v1/partner/guides",
            body='{"title":"Patience","file_name":"patience.pdf","resource_key":"patience"}',
        ),
        None,
    )
    assert response["statusCode"] == 409


def test_missing_guide_is_not_found(
    api_gateway_event: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    _patch_repo(monkeypatch, _Repo(None))
    missing = uuid4()
    with pytest.raises(NotFoundError):
        partner_guides._get_website_guide(
            {},
            missing,
        )
