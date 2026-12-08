"""Token-authenticated website guides.

An admin token can add a guide. User and admin tokens can list and retrieve
the guides already on the public website: public assets of type ``guide``
tagged ``client_document``. Create forces those three fields and returns the
presigned upload URL from the admin asset create path.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.api.admin_request import parse_body, parse_uuid, query_param
from app.api.assets.admin_assets import _create_asset
from app.api.assets.assets_common import (
    paginate_response,
    parse_content_language_query_param,
    parse_cursor,
    parse_limit,
)
from app.api.assets.assets_serializers import serialize_asset
from app.api.partner.token_auth import require_api_token, token_actor_sub
from app.api.shared_request import route_has_prefix, split_route_parts
from app.db.engine import get_engine
from app.db.models.asset import Asset
from app.db.models.enums import AssetType, AssetVisibility
from app.db.models.tag import AssetTag, Tag
from app.db.repositories.asset import AssetRepository
from app.exceptions import ConflictError, NotFoundError
from app.services.asset_expense_tagging import CLIENT_DOCUMENT_TAG_NAME
from app.utils import json_response, method_not_allowed, not_found

_RESOURCE_KEY_INDEX = "assets_resource_key_unique_idx"


def handle_partner_guides_request(
    event: Mapping[str, Any],
    method: str,
    path: str,
) -> dict[str, Any]:
    """Handle /v1/partner/guides routes."""
    parts = split_route_parts(path)
    if not route_has_prefix(parts, "partner", "guides"):
        return not_found(event)

    token = require_api_token(event, method)
    if len(parts) == 2:
        if method == "GET":
            return _list_website_guides(event)
        if method == "POST":
            return _add_website_guide(event, token_actor_sub(token))
        return method_not_allowed(event)
    if len(parts) != 3:
        return not_found(event)
    if method != "GET":
        return method_not_allowed(event)
    return _get_website_guide(event, parse_uuid(parts[2]))


def _list_website_guides(event: Mapping[str, Any]) -> dict[str, Any]:
    limit = parse_limit(event)
    cursor = parse_cursor(event)
    language = parse_content_language_query_param(query_param(event, "language"))
    with Session(get_engine()) as session:
        rows = list_website_guide_rows(
            session,
            limit=limit + 1,
            cursor=cursor,
            language=language,
        )
    return paginate_response(
        items=rows,
        limit=limit,
        event=event,
        serializer=serialize_asset,
    )


def list_website_guide_rows(
    session: Session,
    *,
    limit: int,
    cursor: UUID | None,
    language: str | None,
) -> list[Asset]:
    """Public guide assets tagged client_document, oldest id first."""
    client_tag_ids = select(Tag.id).where(
        func.lower(Tag.name) == CLIENT_DOCUMENT_TAG_NAME.lower()
    )
    tagged_asset_ids = select(AssetTag.asset_id).where(
        AssetTag.tag_id.in_(client_tag_ids)
    )
    statement = select(Asset).where(
        Asset.visibility == AssetVisibility.PUBLIC,
        Asset.asset_type == AssetType.GUIDE,
        Asset.id.in_(tagged_asset_ids),
    )
    if language is not None:
        statement = statement.where(Asset.content_language == language)
    if cursor is not None:
        statement = statement.where(Asset.id > cursor)
    statement = (
        statement.options(selectinload(Asset.asset_tags).selectinload(AssetTag.tag))
        .order_by(Asset.id)
        .limit(limit)
    )
    return list(session.execute(statement).scalars().all())


def _get_website_guide(event: Mapping[str, Any], guide_id: UUID) -> dict[str, Any]:
    with Session(get_engine()) as session:
        asset = AssetRepository(session).get_with_asset_tags(guide_id)
        if asset is None or not _is_website_guide(asset):
            raise NotFoundError("Guide", str(guide_id))
        payload = serialize_asset(asset)
    return json_response(200, {"asset": payload}, event=event)


def _add_website_guide(event: Mapping[str, Any], actor: str) -> dict[str, Any]:
    try:
        return _create_asset(_website_guide_event(event), actor)
    except IntegrityError as exc:
        if _resource_key_conflict(exc):
            raise ConflictError(
                "resource_key_taken",
                field="resource_key",
            ) from exc
        raise


def _website_guide_event(event: Mapping[str, Any]) -> dict[str, Any]:
    """Force the fields that place a new asset on the public guide library."""
    body = parse_body(event)
    if not isinstance(body, dict):
        body = {}
    forced = dict(body)
    forced["asset_type"] = "guide"
    forced["visibility"] = "public"
    forced["client_tag"] = CLIENT_DOCUMENT_TAG_NAME
    cloned = dict(event)
    cloned["body"] = json.dumps(forced)
    return cloned


def _is_website_guide(asset: object) -> bool:
    if getattr(asset, "asset_type", None) != AssetType.GUIDE:
        return False
    if getattr(asset, "visibility", None) != AssetVisibility.PUBLIC:
        return False
    for link in getattr(asset, "asset_tags", []) or []:
        tag = getattr(link, "tag", None)
        name = getattr(tag, "name", None)
        if isinstance(name, str) and name.lower() == CLIENT_DOCUMENT_TAG_NAME:
            return True
    return False


def _resource_key_conflict(exc: IntegrityError) -> bool:
    orig = getattr(exc, "orig", None)
    diag = getattr(orig, "diag", None)
    if getattr(diag, "constraint_name", None) == _RESOURCE_KEY_INDEX:
        return True
    return _RESOURCE_KEY_INDEX in str(orig or exc)
