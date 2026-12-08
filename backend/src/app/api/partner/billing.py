"""Token-authenticated customer billing API.

``user`` tokens may GET invoices, payments, invoice PDFs, and the recent
enrollment picker. ``admin`` tokens may create and issue invoices, email and
void them, delete drafts, record and confirm payments, update manual inbound
rows, and allocate succeeded payments. Payloads match ``/v1/admin/billing``.
CSV export, payment delete, and the dashboard bill-to lookup stay on Cognito
admin routes.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.api.admin_billing_allocations import _create_allocation
from app.api.admin_billing_enrollment_queries import (
    list_recent_enrollments_for_invoicing,
)
from app.api.admin_billing_invoice_drafts import _create_invoice_draft
from app.api.admin_billing_invoice_queries import (
    get_invoice,
    get_invoice_pdf_download,
    list_invoices,
)
from app.api.admin_billing_invoices import (
    _delete_draft_invoice,
    _email_invoice,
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
from app.api.partner.token_auth import require_api_token, token_actor_sub
from app.api.shared_request import route_has_prefix, split_route_parts
from app.utils import method_not_allowed, not_found


def handle_public_billing_request(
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
    return _dispatch(
        event,
        method,
        parts,
        user_sub=token_actor_sub(token),
        request_id=request_id(event),
    )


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
    if len(parts) == 4:
        payment_id = parse_uuid(parts[3])
        if method == "GET":
            return _get_payment(
                event, payment_id, user_sub=user_sub, request_id=request_id
            )
        if method == "PATCH":
            return _update_manual_inbound_payment(
                event, payment_id, user_sub=user_sub, request_id=request_id
            )
        return method_not_allowed(event)
    if len(parts) == 5 and parts[4] == "confirm":
        payment_id = parse_uuid(parts[3])
        if method == "POST":
            return _confirm_payment(
                event, payment_id, user_sub=user_sub, request_id=request_id
            )
        return method_not_allowed(event)
    return not_found(event)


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
    if len(parts) == 4:
        invoice_id = parse_uuid(parts[3])
        if method == "GET":
            return get_invoice(
                event, invoice_id, user_sub=user_sub, request_id=request_id
            )
        if method == "DELETE":
            return _delete_draft_invoice(
                event, invoice_id, user_sub=user_sub, request_id=request_id
            )
        return method_not_allowed(event)
    if len(parts) != 5:
        return not_found(event)
    invoice_id = parse_uuid(parts[3])
    action = parts[4]
    if action == "pdf":
        if method == "GET":
            return get_invoice_pdf_download(
                event, invoice_id, user_sub=user_sub, request_id=request_id
            )
        return method_not_allowed(event)
    if action == "issue" and method == "POST":
        return _issue_invoice(
            event, invoice_id, user_sub=user_sub, request_id=request_id
        )
    if action == "void" and method == "POST":
        return _void_invoice(
            event, invoice_id, user_sub=user_sub, request_id=request_id
        )
    if action == "email" and method == "POST":
        return _email_invoice(
            event, invoice_id, user_sub=user_sub, request_id=request_id
        )
    if action in {"issue", "void", "email"}:
        return method_not_allowed(event)
    return not_found(event)
