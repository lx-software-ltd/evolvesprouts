"""Token-authenticated public CRM contacts API.

``user`` tokens may GET only. ``admin`` tokens may create, update, delete, and
merge. ``POST /v1/public/contacts/merge`` calls the admin contact-merge handler
(at most 10 contacts). After commit, emails that left the keeper are archived
in Mailchimp; that call is best effort. Payloads match the admin contact
contract, including email, phone, and date of birth. Standalone contact notes
are exposed. Services and Mailchimp sync jobs are not.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.api.admin_contact_notes import (
    create_contact_note,
    delete_contact_note,
    list_contact_notes,
    update_contact_note,
)
from app.api.admin_contacts_delete import delete_contact
from app.api.admin_contacts_merge import merge_contacts_request
from app.api.admin_contacts_mutations import (
    create_contact,
    update_contact,
)
from app.api.admin_contacts_related import related_flags_for_contacts
from app.api.admin_entities_helpers import (
    parse_active_filter,
    parse_contact_type_filter,
    parse_limit,
)
from app.api.admin_entities_serializers import serialize_contact_summary
from app.api.admin_request import encode_cursor, parse_cursor, parse_uuid, query_param
from app.api.admin_validators import validate_string_length
from app.api.partner.token_auth import require_api_token, token_actor_sub
from app.api.shared_request import route_has_prefix, split_route_parts
from app.db.engine import get_engine
from app.db.repositories import ContactRepository
from app.exceptions import NotFoundError
from app.services.completion_certificate_common import (
    contact_ids_with_issued_certificates,
)
from app.utils import json_response, method_not_allowed, not_found
from app.utils.logging import get_logger

logger = get_logger(__name__)


def route_exists(path: str) -> bool:
    """True when this handler owns the path, including a wrong method."""
    parts = split_route_parts(path)
    if not route_has_prefix(parts, "partner", "contacts"):
        return False
    if len(parts) == 2:
        return True
    if len(parts) == 3:
        return True
    return len(parts) in {4, 5} and parts[3] == "notes"


def handle_partner_contacts_request(
    event: Mapping[str, Any],
    method: str,
    path: str,
) -> dict[str, Any]:
    """Handle /v1/public/contacts routes."""
    if not route_exists(path):
        return not_found(event)

    token = require_api_token(event, method)
    parts = split_route_parts(path)
    actor_sub = token_actor_sub(token)

    if len(parts) == 3 and parts[2] == "merge":
        if method == "POST":
            return merge_contacts_request(event, actor_sub=actor_sub)
        return method_not_allowed(event)

    if len(parts) == 2:
        if method == "GET":
            return _list_contacts(event)
        if method == "POST":
            return create_contact(event, actor_sub=actor_sub)
        return method_not_allowed(event)

    contact_id = parse_uuid(parts[2])
    if len(parts) == 3:
        if method == "GET":
            return _get_contact(event, contact_id=contact_id)
        if method == "PATCH":
            return update_contact(event, contact_id=contact_id, actor_sub=actor_sub)
        if method == "DELETE":
            return delete_contact(event, contact_id=contact_id, actor_sub=actor_sub)
        return method_not_allowed(event)

    if len(parts) == 4 and parts[3] == "notes":
        if method == "GET":
            return list_contact_notes(event, contact_id=contact_id, actor_sub=actor_sub)
        if method == "POST":
            return create_contact_note(
                event, contact_id=contact_id, actor_sub=actor_sub
            )
        return method_not_allowed(event)

    if len(parts) == 5 and parts[3] == "notes":
        note_id = parse_uuid(parts[4])
        if method == "PATCH":
            return update_contact_note(
                event,
                contact_id=contact_id,
                note_id=note_id,
                actor_sub=actor_sub,
            )
        if method == "DELETE":
            return delete_contact_note(
                event,
                contact_id=contact_id,
                note_id=note_id,
                actor_sub=actor_sub,
            )
        return method_not_allowed(event)

    return not_found(event)


def _list_contacts(event: Mapping[str, Any]) -> dict[str, Any]:
    limit = parse_limit(event)
    cursor = parse_cursor(query_param(event, "cursor"))
    query = validate_string_length(
        query_param(event, "query"),
        "query",
        max_length=255,
        required=False,
    )
    active = parse_active_filter(query_param(event, "active"))
    contact_type = parse_contact_type_filter(query_param(event, "contact_type"))

    logger.info("Listing public CRM contacts")

    with Session(get_engine()) as session:
        repository = ContactRepository(session)
        rows = repository.list_for_admin(
            limit=limit + 1,
            cursor=cursor,
            query=query,
            active=active,
            contact_type=contact_type,
        )
        has_more = len(rows) > limit
        page_rows = rows[:limit]
        next_cursor = (
            encode_cursor(page_rows[-1].id) if has_more and page_rows else None
        )
        total_count = repository.count_for_admin(
            query=query, active=active, contact_type=contact_type
        )
        note_counts = repository.count_standalone_notes_for_contacts(
            [r.id for r in page_rows]
        )
        cert_contact_ids = contact_ids_with_issued_certificates(
            session, [r.id for r in page_rows]
        )
        related_flags = related_flags_for_contacts(session, [r.id for r in page_rows])
        return json_response(
            200,
            {
                "items": [
                    serialize_contact_summary(
                        r,
                        standalone_note_count=note_counts.get(r.id, 0),
                        has_completion_certificate=r.id in cert_contact_ids,
                        **related_flags[r.id].as_serializer_kwargs(),
                    )
                    for r in page_rows
                ],
                "next_cursor": next_cursor,
                "total_count": total_count,
            },
            event=event,
        )


def _get_contact(event: Mapping[str, Any], *, contact_id: UUID) -> dict[str, Any]:
    with Session(get_engine()) as session:
        repository = ContactRepository(session)
        contact = repository.get_by_id_for_admin(contact_id)
        if contact is None:
            raise NotFoundError("Contact", str(contact_id))
        note_counts = repository.count_standalone_notes_for_contacts([contact.id])
        cert_ids = contact_ids_with_issued_certificates(session, [contact.id])
        related_flags = related_flags_for_contacts(session, [contact.id])
        return json_response(
            200,
            {
                "contact": serialize_contact_summary(
                    contact,
                    standalone_note_count=note_counts.get(contact.id, 0),
                    has_completion_certificate=contact.id in cert_ids,
                    **related_flags[contact.id].as_serializer_kwargs(),
                )
            },
            event=event,
        )
