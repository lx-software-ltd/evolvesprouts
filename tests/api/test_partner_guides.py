"""Partner tokens list, retrieve, publish, and delete website guides."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest
from app.api.admin import lambda_handler
from app.api.partner import guides as partner_guides
from app.db.models.enums import AssetType, AssetVisibility
from app.db.repositories.asset import AssetRepository
from app.utils import json_response
from botocore.exceptions import ClientError
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError

pytestmark = [pytest.mark.access_real, pytest.mark.seed_grants]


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
        "asset_tags": [SimpleNamespace(tag=SimpleNamespace(name="client_document"))],
        "title": "Patience",
        "created_by": "api-key:owner",
        "s3_key": "assets/patience.pdf",
    }
    values.update(overrides)
    return SimpleNamespace(**values)


class _Repo:
    def __init__(self, guide: object) -> None:
        self.guide = guide
        self.deleted = False

    def get_with_asset_tags(self, asset_id: object) -> object:
        if self.guide is None or getattr(self.guide, "id", None) != asset_id:
            return None
        return self.guide

    def delete(self, _asset: object) -> None:
        self.deleted = True


class _Session:
    def __enter__(self) -> _Session:
        return self

    def __exit__(self, *_args: object) -> bool:
        return False

    def commit(self) -> None:
        return None


def _patch_repo(monkeypatch: pytest.MonkeyPatch, repo: _Repo) -> None:
    monkeypatch.setattr(partner_guides, "AssetRepository", lambda _session: repo)
    monkeypatch.setattr(partner_guides, "Session", lambda _engine: _Session())
    monkeypatch.setattr(partner_guides, "get_engine", lambda: object())
    monkeypatch.setattr(partner_guides, "set_audit_context", lambda *_a, **_k: None)
    monkeypatch.setattr(
        partner_guides,
        "serialize_partner_guide",
        lambda asset: {"id": str(asset.id), "title": asset.title},
    )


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

    AssetRepository(_RecordingSession()).list_client_public_resources(  # type: ignore[arg-type]
        limit=5,
        cursor=None,
        language="en",
        asset_type=AssetType.GUIDE,
    )
    values = captured["params"]
    assert isinstance(values, set)
    assert AssetType.GUIDE in values or "guide" in values
    assert AssetVisibility.PUBLIC in values or "public" in values
    assert "client_document" in values
    assert "en" in values


def test_partner_payload_omits_storage_key_and_actor(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        partner_guides,
        "serialize_asset",
        lambda _asset: {
            "id": "1",
            "title": "Patience",
            "s3_key": "assets/secret.pdf",
            "created_by": "cognito-sub",
            "tags": [{"name": "client_document"}],
        },
    )
    assert partner_guides.serialize_partner_guide(object()) == {  # type: ignore[arg-type]
        "id": "1",
        "title": "Patience",
    }


def test_user_token_cannot_add_a_guide(api_gateway_event: Any) -> None:
    response = lambda_handler(
        _event(
            api_gateway_event,
            "POST",
            "/v1/partner/guides",
            scope="user",
            body='{"title":"Patience","file_name":"patience.pdf","resource_key":"patience"}',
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

    class _ListRepo:
        def list_client_public_resources(self, **kwargs: object) -> list[object]:
            seen.update(kwargs)
            return [guide]

    monkeypatch.setattr(partner_guides, "AssetRepository", lambda _session: _ListRepo())
    monkeypatch.setattr(partner_guides, "Session", lambda _engine: _Session())
    monkeypatch.setattr(partner_guides, "get_engine", lambda: object())
    monkeypatch.setattr(
        partner_guides,
        "serialize_partner_guide",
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
    assert seen["language"] == "en"
    assert seen["asset_type"] == AssetType.GUIDE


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
    body = json.loads(response["body"])
    assert response["statusCode"] == 404
    assert body["status"] == 404
    assert body["code"] == "not_found"


def test_missing_guide_is_not_found(
    api_gateway_event: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    _patch_repo(monkeypatch, _Repo(None))
    response = lambda_handler(
        _event(api_gateway_event, "GET", f"/v1/partner/guides/{uuid4()}"),
        None,
    )
    body = json.loads(response["body"])
    assert response["statusCode"] == 404
    assert body["code"] == "not_found"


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


def test_admin_create_stays_off_the_website_until_publish(
    api_gateway_event: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    key_id = str(uuid4())
    seen: dict[str, object] = {}

    def _create(event: Any, created_by: str) -> dict[str, Any]:
        seen["body"] = json.loads(event["body"])
        seen["actor"] = created_by
        return json_response(
            201,
            {
                "asset": {
                    "id": "new",
                    "s3_key": "assets/new.pdf",
                    "created_by": created_by,
                    "tags": [],
                },
                "upload_url": "https://uploads.example.com/guide",
            },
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
                    "fileName": "patience.pdf",
                    "resourceKey": "patience",
                    "assetType": "document",
                    "clientTag": None,
                    "contentType": "application/pdf",
                    "visibility": "public",
                }
            ),
        ),
        None,
    )
    assert response["statusCode"] == 201
    returned = json.loads(response["body"])["asset"]
    assert "s3_key" not in returned
    assert "created_by" not in returned
    assert seen["actor"] == f"api-key:{key_id}"
    body = seen["body"]
    assert isinstance(body, dict)
    assert body["title"] == "Patience"
    assert body["asset_type"] == "guide"
    assert body["visibility"] == "restricted"
    assert body["client_tag"] is None
    assert body["content_type"] == "application/pdf"
    assert body["resourceKey"] == "patience"


def test_create_requires_resource_key_and_rejects_html(
    api_gateway_event: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        partner_guides,
        "_create_asset",
        lambda *_a, **_k: (_ for _ in ()).throw(AssertionError("create ran")),
    )
    missing = lambda_handler(
        _event(
            api_gateway_event,
            "POST",
            "/v1/partner/guides",
            body='{"title":"Patience","file_name":"patience.pdf"}',
        ),
        None,
    )
    html = lambda_handler(
        _event(
            api_gateway_event,
            "POST",
            "/v1/partner/guides",
            body=json.dumps(
                {
                    "title": "Patience",
                    "file_name": "patience.pdf",
                    "resource_key": "patience",
                    "content_type": "text/html",
                }
            ),
        ),
        None,
    )
    assert missing["statusCode"] == 400
    assert html["statusCode"] == 400
    assert "content_type" in html["body"]


def test_duplicate_resource_key_is_a_conflict(
    api_gateway_event: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    def _create(_event: Any, _created_by: str) -> dict[str, Any]:
        raise IntegrityError("INSERT", {}, Exception("assets_resource_key_unique_idx"))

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


def test_publish_requires_the_uploaded_file(
    api_gateway_event: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    key_id = str(uuid4())
    guide = _guide(
        visibility=AssetVisibility.RESTRICTED,
        asset_tags=[],
        created_by=f"api-key:{key_id}",
    )
    _patch_repo(monkeypatch, _Repo(guide))
    monkeypatch.setattr(
        partner_guides,
        "head_s3_object",
        lambda **_k: (_ for _ in ()).throw(
            ClientError(
                {
                    "Error": {"Code": "404"},
                    "ResponseMetadata": {"HTTPStatusCode": 404},
                },
                "HeadObject",
            )
        ),
    )
    response = lambda_handler(
        _event(
            api_gateway_event,
            "POST",
            f"/v1/partner/guides/{guide.id}/publish",
            api_key_id=key_id,
        ),
        None,
    )
    assert response["statusCode"] == 409


def test_owner_can_delete_a_guide_and_others_cannot(
    api_gateway_event: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    key_id = str(uuid4())
    guide = _guide(created_by=f"api-key:{key_id}")
    repo = _Repo(guide)
    _patch_repo(monkeypatch, repo)
    monkeypatch.setattr(partner_guides, "delete_s3_object", lambda **_k: None)
    denied = lambda_handler(
        _event(
            api_gateway_event,
            "DELETE",
            f"/v1/partner/guides/{guide.id}",
            api_key_id=str(uuid4()),
        ),
        None,
    )
    assert denied["statusCode"] == 404
    assert repo.deleted is False
    deleted = lambda_handler(
        _event(
            api_gateway_event,
            "DELETE",
            f"/v1/partner/guides/{guide.id}",
            api_key_id=key_id,
        ),
        None,
    )
    assert deleted["statusCode"] == 204
    assert repo.deleted is True


def test_user_token_cannot_delete_a_guide(api_gateway_event: Any) -> None:
    response = lambda_handler(
        _event(
            api_gateway_event,
            "DELETE",
            f"/v1/partner/guides/{uuid4()}",
            scope="user",
        ),
        None,
    )
    assert response["statusCode"] == 403


def test_owner_cannot_delete_an_invoice_or_expense_guide(
    api_gateway_event: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    key_id = str(uuid4())
    guide = _guide(
        created_by=f"api-key:{key_id}",
        asset_tags=[SimpleNamespace(tag=SimpleNamespace(name="expense_attachment"))],
    )
    repo = _Repo(guide)
    _patch_repo(monkeypatch, repo)
    response = lambda_handler(
        _event(
            api_gateway_event,
            "DELETE",
            f"/v1/partner/guides/{guide.id}",
            api_key_id=key_id,
        ),
        None,
    )
    assert response["statusCode"] == 400
    assert repo.deleted is False


def test_publish_makes_an_uploaded_guide_public(
    api_gateway_event: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    key_id = str(uuid4())
    guide = _guide(
        visibility=AssetVisibility.RESTRICTED,
        asset_tags=[],
        created_by=f"api-key:{key_id}",
    )
    seen: list[object] = []

    class _PublishRepo(_Repo):
        def update_asset(self, asset: Any, **kwargs: object) -> Any:
            seen.append(kwargs.get("visibility"))
            asset.visibility = kwargs["visibility"]
            return asset

        def set_client_document_tag_link(
            self, _asset_id: object, *, link: bool
        ) -> None:
            seen.append(link)
            guide.asset_tags = [
                SimpleNamespace(tag=SimpleNamespace(name="client_document"))
            ]

    _patch_repo(monkeypatch, _PublishRepo(guide))
    monkeypatch.setattr(
        partner_guides,
        "head_s3_object",
        lambda **_k: {"ContentLength": 12, "ContentType": "application/pdf"},
    )
    monkeypatch.setattr(
        partner_guides,
        "ensure_default_share_link_for_public_asset",
        lambda *_a, **_k: seen.append("share"),
    )
    response = lambda_handler(
        _event(
            api_gateway_event,
            "POST",
            f"/v1/partner/guides/{guide.id}/publish",
            api_key_id=key_id,
        ),
        None,
    )
    assert response["statusCode"] == 200
    assert seen == [AssetVisibility.PUBLIC, True, "share"]
