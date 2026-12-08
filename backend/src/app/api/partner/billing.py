"""Token-authenticated customer billing API.

Only an admin token with ``billing_enabled`` may call these routes. Writes
require ``Idempotency-Key``. Invoice email goes only to the bill-to party,
and only when the message will actually be sent. PDF download returns an
already stored issued PDF and does not render a preview.
"""

from __future__ import annotations

import time
from collections.abc import Mapping
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.api.admin_billing_allocations import _create_allocation
from app.api.admin_billing_enrollment_queries import (
    list_recent_enrollments_for_invoicing,
)
from app.api.admin_billing_invoice_drafts import _create_invoice_draft
from app.api.admin_billing_invoice_queries import get_invoice, list_invoices
from app.api.admin_billing_invoices import (
    _delete_draft_invoice,
    _issue_invoice,
    _void_invoice,
)
from app.api.admin_billing_payments import (
    _confirm_payment,
    _create_payment,
    _get_payment,
    _list_payments,
    _update_manual_inbound_payment,
)
from app.api.admin_request import parse_uuid, request_id
from app.api.assets.assets_storage import (
    generate_download_url,
    signed_link_no_cache_headers,
)
from app.api.partner.billing_email import email_issued_invoice
from app.api.partner.billing_idempotency import apply_idempotency
from app.api.partner.token_auth import (
    ApiTokenContext,
    require_api_token,
    token_actor_sub,
)
from app.api.shared_request import route_has_prefix, split_route_parts
from app.db.audit import session_with_audit
from app.db.engine import get_engine
from app.db.models.api_key import ApiKey
from app.db.models.customer_invoice import CustomerInvoice
from app.exceptions import AuthorizationError, NotFoundError
from app.services.api_keys import SCOPE_ADMIN
from app.utils import json_response, method_not_allowed, not_found

_INVOICE_ACTIONS = frozenset({"pdf", "issue", "void", "email"})


def handle_partner_billing_request(
    event: Mapping[str, Any],
    method: str,
    path: str,
) -> dict[str, Any]:
    """Handle /v1/partner/billing routes."""
    parts = split_route_parts(path)
    if not route_has_prefix(parts, "partner", "billing"):
        return not_found(event)

    token = require_api_token(event, method)
    if len(parts) < 3:
        return not_found(event)
    allowed = _method_allowed(parts, method)
    if allowed is None:
        return not_found(event)
    if not allowed:
        return method_not_allowed(event)
    _require_billing_access(token)
    actor = token_actor_sub(token)
    req = request_id(event)

    def invoke() -> dict[str, Any]:
        return _dispatch(event, method, parts, user_sub=actor, request_id=req)

    return apply_idempotency(
        event,
        api_key_id=token.api_key_id,
        method=method,
        path=path,
        invoke=invoke,
    )


def _method_allowed(parts: list[str], method: str) -> bool | None:
    """Return True when the method is routed, False for 405, None for 404.

    This runs before the billing-grant lookup so an unsupported method does
    not touch the database.
    """
    sub = parts[2]
    if sub == "payments" and len(parts) == 3:
        return method in {"GET", "POST"}
    if sub == "payments" and len(parts) == 4:
        return method in {"GET", "PATCH"}
    if sub == "payments" and len(parts) == 5:
        if parts[4] != "confirm":
            return None
        return method == "POST"
    if sub == "invoices" and len(parts) == 3:
        return method in {"GET", "POST"}
    if sub == "invoices" and len(parts) == 4:
        return method in {"GET", "DELETE"}
    if sub == "invoices" and len(parts) == 5:
        action = parts[4]
        if action not in _INVOICE_ACTIONS:
            return None
        if action == "pdf":
            return method == "GET"
        return method == "POST"
    if sub == "enrollments" and len(parts) == 4 and parts[3] == "recent-for-invoicing":
        return method == "GET"
    if sub == "allocations" and len(parts) == 3:
        return method == "POST"
    return None


def _require_billing_access(token: ApiTokenContext) -> None:
    if token.scope != SCOPE_ADMIN:
        raise AuthorizationError("Billing routes require an admin API token")
    if not _billing_enabled(token.api_key_id):
        raise AuthorizationError("Billing is not enabled for this API token")


def _billing_enabled(api_key_id: str) -> bool:
    with Session(get_engine()) as session:
        row = session.get(ApiKey, UUID(api_key_id))
    return bool(row and row.billing_enabled)


def _dispatch(
    event: Mapping[str, Any],
    method: str,
    parts: list[str],
    *,
    user_sub: str,
    request_id: str,
) -> dict[str, Any]:
    sub = parts[2]
    if sub == "payments":
        return _route_payments(
            event, method, parts, user_sub=user_sub, request_id=request_id
        )
    if sub == "invoices":
        return _route_invoices(
            event, method, parts, user_sub=user_sub, request_id=request_id
        )
    if sub == "enrollments" and len(parts) == 4 and parts[3] == "recent-for-invoicing":
        if method == "GET":
            return list_recent_enrollments_for_invoicing(
                event, user_sub=user_sub, request_id=request_id
            )
        return method_not_allowed(event)
    if sub == "allocations" and len(parts) == 3:
        if method == "POST":
            return _create_allocation(event, user_sub=user_sub, request_id=request_id)
        return method_not_allowed(event)
    return not_found(event)


def _route_payments(
    event: Mapping[str, Any],
    method: str,
    parts: list[str],
    *,
    user_sub: str,
    request_id: str,
) -> dict[str, Any]:
    if len(parts) == 3:
        if method == "GET":
            return _list_payments(event, user_sub=user_sub, request_id=request_id)
        if method == "POST":
            return _create_payment(event, user_sub=user_sub, request_id=request_id)
        return method_not_allowed(event)
    if len(parts) == 5:
        if parts[4] != "confirm":
            return not_found(event)
        payment_id = parse_uuid(parts[3])
        if method == "POST":
            return _confirm_payment(
                event, payment_id, user_sub=user_sub, request_id=request_id
            )
        return method_not_allowed(event)
    if len(parts) != 4:
        return not_found(event)
    payment_id = parse_uuid(parts[3])
    if method == "GET":
        return _get_payment(event, payment_id, user_sub=user_sub, request_id=request_id)
    if method == "PATCH":
        return _update_manual_inbound_payment(
            event, payment_id, user_sub=user_sub, request_id=request_id
        )
    return method_not_allowed(event)


def _route_invoices(
    event: Mapping[str, Any],
    method: str,
    parts: list[str],
    *,
    user_sub: str,
    request_id: str,
) -> dict[str, Any]:
    if len(parts) == 3:
        if method == "GET":
            return list_invoices(event, user_sub=user_sub, request_id=request_id)
        if method == "POST":
            return _create_invoice_draft(
                event, user_sub=user_sub, request_id=request_id
            )
        return method_not_allowed(event)
    if len(parts) == 5:
        action = parts[4]
        if action not in _INVOICE_ACTIONS:
            return not_found(event)
        invoice_id = parse_uuid(parts[3])
        return _invoice_action(
            event,
            method,
            action,
            invoice_id,
            user_sub=user_sub,
            request_id=request_id,
        )
    if len(parts) != 4:
        return not_found(event)
    invoice_id = parse_uuid(parts[3])
    if method == "GET":
        return get_invoice(event, invoice_id, user_sub=user_sub, request_id=request_id)
    if method == "DELETE":
        return _delete_draft_invoice(
            event, invoice_id, user_sub=user_sub, request_id=request_id
        )
    return method_not_allowed(event)


def _invoice_action(
    event: Mapping[str, Any],
    method: str,
    action: str,
    invoice_id: UUID,
    *,
    user_sub: str,
    request_id: str,
) -> dict[str, Any]:
    if action == "pdf":
        if method != "GET":
            return method_not_allowed(event)
        return _issued_pdf_download(
            event, invoice_id, user_sub=user_sub, request_id=request_id
        )
    if method != "POST":
        return method_not_allowed(event)
    if action == "issue":
        return _issue_invoice(
            event, invoice_id, user_sub=user_sub, request_id=request_id
        )
    if action == "void":
        return _void_invoice(
            event, invoice_id, user_sub=user_sub, request_id=request_id
        )
    return email_issued_invoice(
        event, invoice_id, user_sub=user_sub, request_id=request_id
    )


def _issued_pdf_download(
    event: Mapping[str, Any],
    invoice_id: UUID,
    *,
    user_sub: str,
    request_id: str | None,
) -> dict[str, Any]:
    """Return a signed URL for a PDF that is already stored. Do not render one."""
    with session_with_audit(user_sub, request_id) as session:
        invoice = session.get(CustomerInvoice, invoice_id)
        stored = (invoice.issued_pdf_s3_key or "").strip() if invoice else ""
        if invoice is None or not stored:
            raise NotFoundError("CustomerInvoice", str(invoice_id))
        download = generate_download_url(
            s3_key=stored,
            cache_bust_key=str(time.time_ns()),
        )
    return json_response(
        200,
        {
            "downloadUrl": download["download_url"],
            "expiresAt": download["expires_at"],
        },
        headers=signed_link_no_cache_headers(),
        event=event,
    )
