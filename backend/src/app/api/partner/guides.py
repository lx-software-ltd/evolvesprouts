"""Token-authenticated website guides.

List and get return public ``guide`` assets tagged ``client_document``.
That is the guide slice of the public library, which also includes video,
pdf, and document assets. Create stores a restricted guide and a presigned
upload. The guide stays off the website until the creating token publishes
it after the file is in storage. That same token can delete it.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any
from uuid import UUID

from botocore.exceptions import ClientError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.admin_request import parse_body, parse_uuid, query_param, request_id
from app.api.assets.admin_assets import _create_asset
from app.api.assets.admin_share_links import ensure_default_share_link_for_public_asset
from app.api.assets.assets_common import (
    paginate_response,
    parse_content_language_query_param,
    parse_cursor,
    parse_limit,
)
from app.api.assets.assets_serializers import (
    asset_links_restricted_system_document,
    serialize_asset,
)
from app.api.assets.assets_storage import delete_s3_object, head_s3_object
from app.api.partner.token_auth import require_api_token, token_actor_sub
from app.api.shared_request import route_has_prefix, split_route_parts
from app.db.audit import set_audit_context
from app.db.engine import get_engine
from app.db.models.asset import Asset
from app.db.models.enums import AssetType, AssetVisibility
from app.db.repositories.asset import AssetRepository
from app.exceptions import ConflictError, NotFoundError, ValidationError
from app.services.asset_expense_tagging import CLIENT_DOCUMENT_TAG_NAME
from app.utils import json_response, method_not_allowed, not_found

_RESOURCE_KEY_INDEX = "assets_resource_key_unique_idx"
_ALLOWED_CONTENT_TYPES = frozenset(
    {
        "application/pdf",
        "image/gif",
        "image/jpeg",
        "image/png",
        "image/webp",
        "video/mp4",
        "video/quicktime",
        "video/webm",
    }
)
_DEFAULT_CONTENT_TYPE = "application/pdf"


def route_exists(path: str) -> bool:
    """True when this handler owns the path, including a wrong method."""
    parts = split_route_parts(path)
    if not route_has_prefix(parts, "partner", "guides"):
        return False
    if len(parts) in {2, 3}:
        return True
    return len(parts) == 4 and parts[3] == "publish"


def handle_partner_guides_request(
    event: Mapping[str, Any],
    method: str,
    path: str,
) -> dict[str, Any]:
    """Handle /v1/partner/guides routes."""
    if not route_exists(path):
        return not_found(event)

    token = require_api_token(event, method)
    parts = split_route_parts(path)
    actor = token_actor_sub(token)
    if len(parts) == 2:
        if method == "GET":
            return _list_website_guides(event)
        if method == "POST":
            return _add_guide(event, actor)
        return method_not_allowed(event)
    if len(parts) == 4 and parts[3] == "publish":
        if method != "POST":
            return method_not_allowed(event)
        return _publish_guide(event, parse_uuid(parts[2]), actor)
    if len(parts) != 3:
        return not_found(event)
    guide_id = parse_uuid(parts[2])
    if method == "GET":
        return _get_website_guide(event, guide_id)
    if method == "DELETE":
        return _delete_owned_guide(event, guide_id, actor)
    return method_not_allowed(event)


def _list_website_guides(event: Mapping[str, Any]) -> dict[str, Any]:
    limit = parse_limit(event)
    cursor = parse_cursor(event)
    language = parse_content_language_query_param(query_param(event, "language"))
    with Session(get_engine()) as session:
        rows = AssetRepository(session).list_client_public_resources(
            limit=limit + 1,
            cursor=cursor,
            language=language,
            asset_type=AssetType.GUIDE,
        )
    return paginate_response(
        items=rows,
        limit=limit,
        event=event,
        serializer=serialize_partner_guide,
    )


def serialize_partner_guide(asset: Asset) -> dict[str, Any]:
    """Admin asset fields without storage key, actor, or tag rows."""
    payload = serialize_asset(asset)
    payload.pop("s3_key", None)
    payload.pop("created_by", None)
    payload.pop("tags", None)
    return payload


def _get_website_guide(event: Mapping[str, Any], guide_id: UUID) -> dict[str, Any]:
    with Session(get_engine()) as session:
        asset = AssetRepository(session).get_with_asset_tags(guide_id)
        if asset is None or not _is_website_guide(asset):
            raise NotFoundError("Guide", str(guide_id))
        payload = serialize_partner_guide(asset)
    return json_response(200, {"asset": payload}, event=event)


def _add_guide(event: Mapping[str, Any], actor: str) -> dict[str, Any]:
    try:
        response = _create_asset(_create_event(event), actor)
    except IntegrityError as exc:
        if _resource_key_conflict(exc):
            raise ConflictError("resource_key_taken", field="resource_key") from exc
        raise
    return _trim_asset_body(response)


def _publish_guide(
    event: Mapping[str, Any], guide_id: UUID, actor: str
) -> dict[str, Any]:
    with Session(get_engine()) as session:
        set_audit_context(session, user_id=actor, request_id=request_id(event))
        repository = AssetRepository(session)
        asset = repository.get_with_asset_tags(guide_id)
        if asset is None or not _owned_guide(asset, actor):
            raise NotFoundError("Guide", str(guide_id))
        if not _is_website_guide(asset):
            _require_uploaded(asset.s3_key)
            repository.update_asset(asset, visibility=AssetVisibility.PUBLIC)
            repository.set_client_document_tag_link(guide_id, link=True)
            ensure_default_share_link_for_public_asset(
                repository,
                asset_id=guide_id,
                visibility=AssetVisibility.PUBLIC,
                created_by=actor,
            )
            session.commit()
            asset = repository.get_with_asset_tags(guide_id) or asset
        payload = serialize_partner_guide(asset)
    return json_response(200, {"asset": payload}, event=event)


def _delete_owned_guide(
    event: Mapping[str, Any], guide_id: UUID, actor: str
) -> dict[str, Any]:
    with Session(get_engine()) as session:
        set_audit_context(session, user_id=actor, request_id=request_id(event))
        repository = AssetRepository(session)
        asset = repository.get_with_asset_tags(guide_id)
        if asset is None or not _owned_guide(asset, actor):
            raise NotFoundError("Guide", str(guide_id))
        if asset_links_restricted_system_document(asset):
            raise ValidationError(
                "Cannot delete assets linked to expenses or invoices",
                field="asset",
            )
        delete_s3_object(s3_key=asset.s3_key)
        repository.delete(asset)
        session.commit()
    return json_response(204, {}, event=event)


def _create_event(event: Mapping[str, Any]) -> dict[str, Any]:
    """Force a restricted guide. Publishing is a later call."""
    body = parse_body(event)
    if not isinstance(body, dict):
        body = {}
    _require_resource_key(body)
    forced = dict(body)
    forced["asset_type"] = AssetType.GUIDE.value
    forced["visibility"] = AssetVisibility.RESTRICTED.value
    forced["client_tag"] = None
    forced["content_type"] = _content_type(body)
    cloned = dict(event)
    cloned["body"] = json.dumps(forced)
    return cloned


def _require_resource_key(body: Mapping[str, Any]) -> None:
    if "resource_key" in body:
        raw = body.get("resource_key")
    elif "resourceKey" in body:
        raw = body.get("resourceKey")
    else:
        raw = None
    if not isinstance(raw, str) or not raw.strip():
        raise ValidationError("resource_key is required", field="resource_key")


def _content_type(body: Mapping[str, Any]) -> str:
    if "content_type" in body:
        raw = body.get("content_type")
    elif "contentType" in body:
        raw = body.get("contentType")
    else:
        raw = None
    if raw is None or raw == "":
        return _DEFAULT_CONTENT_TYPE
    if not isinstance(raw, str):
        raise ValidationError("content_type must be a string", field="content_type")
    cleaned = raw.split(";", 1)[0].strip().lower()
    if cleaned not in _ALLOWED_CONTENT_TYPES:
        raise ValidationError(
            "content_type must be a PDF, image, or video type",
            field="content_type",
        )
    return cleaned


def _is_website_guide(asset: Asset) -> bool:
    if asset.asset_type != AssetType.GUIDE:
        return False
    if asset.visibility != AssetVisibility.PUBLIC:
        return False
    for link in asset.asset_tags:
        tag = link.tag
        if tag is not None and tag.name.lower() == CLIENT_DOCUMENT_TAG_NAME:
            return True
    return False


def _owned_guide(asset: Asset | None, actor: str) -> bool:
    return (
        asset is not None
        and asset.asset_type == AssetType.GUIDE
        and asset.created_by == actor
    )


def _require_uploaded(s3_key: str) -> None:
    try:
        head = head_s3_object(s3_key=s3_key)
    except ClientError as exc:
        _raise_upload_missing(exc)
    length = head.get("ContentLength")
    content_type = head.get("ContentType")
    if not isinstance(length, int) or length < 1:
        raise ValidationError(
            "Upload the file before publishing the guide",
            field="file",
            status_code=409,
        )
    if isinstance(content_type, str):
        cleaned = content_type.split(";", 1)[0].strip().lower()
        if cleaned and cleaned not in _ALLOWED_CONTENT_TYPES:
            raise ValidationError(
                "Uploaded file type is not allowed",
                field="content_type",
                status_code=409,
            )


def _raise_upload_missing(exc: ClientError) -> None:
    error = exc.response.get("Error", {})
    code = str(error.get("Code", ""))
    status = int(exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode", 0))
    if status == 404 or code in {"404", "NoSuchKey", "NotFound"}:
        raise ValidationError(
            "Upload the file before publishing the guide",
            field="file",
            status_code=409,
        ) from exc
    raise ValidationError(
        "Could not verify the uploaded file",
        field="file",
        status_code=409,
    ) from exc


def _resource_key_conflict(exc: IntegrityError) -> bool:
    orig = getattr(exc, "orig", None)
    diag = getattr(orig, "diag", None)
    if getattr(diag, "constraint_name", None) == _RESOURCE_KEY_INDEX:
        return True
    return _RESOURCE_KEY_INDEX in str(orig or exc)


def _trim_asset_body(response: dict[str, Any]) -> dict[str, Any]:
    raw = response.get("body")
    if not isinstance(raw, str):
        return response
    body = json.loads(raw)
    asset = body.get("asset") if isinstance(body, dict) else None
    if isinstance(asset, dict):
        asset.pop("s3_key", None)
        asset.pop("created_by", None)
        asset.pop("tags", None)
    trimmed = dict(response)
    trimmed["body"] = json.dumps(body)
    return trimmed
