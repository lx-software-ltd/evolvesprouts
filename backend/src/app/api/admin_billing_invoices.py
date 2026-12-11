"""Admin billing: customer invoice mutations (issue, void, email, delete draft)."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.admin_billing_invoice_draft_helpers import (
    _resolve_bill_to_party_from_invoice_fks,
)
from app.api.admin_billing_payment_create import (
    create_pending_payment_for_issued_invoice,
)
from app.api.admin_request import parse_body
from app.db.audit import AuditService, session_with_audit
from app.db.models import Contact, Family, Organization
from app.db.models.customer_invoice import CustomerInvoice
from app.db.models.customer_payment import CustomerPayment
from app.db.models.enums import BillingBillToKind, BillingInvoiceStatus
from app.db.models.payment_allocation import PaymentAllocation
from app.exceptions import NotFoundError, ValidationError
from app.services.billing_enrollment_confirmation import (
    maybe_confirm_enrollments_on_zero_total_invoice_issue,
)
from app.services.customer_billing import (
    next_invoice_number,
    recompute_invoice_settlement,
    refresh_invoice_pdf,
    send_invoice_email,
)
from app.services.customer_invoice_pdf import (
    add_payment_terms,
    compute_invoice_snapshot_dates,
)
from app.utils import json_response


def _validate_bill_to_fk_for_issue(inv: CustomerInvoice) -> None:
    if inv.bill_to_kind == BillingBillToKind.CONTACT:
        if inv.bill_to_contact_id is None:
            raise ValidationError(
                "Invoice bill-to contact is required before issue",
                field="invoiceId",
            )
        if inv.bill_to_family_id is not None or inv.bill_to_organization_id is not None:
            raise ValidationError(
                "Invoice has inconsistent bill-to foreign keys",
                field="invoiceId",
            )
        return
    if inv.bill_to_kind == BillingBillToKind.FAMILY:
        if inv.bill_to_family_id is None:
            raise ValidationError(
                "Invoice bill-to family is required before issue",
                field="invoiceId",
            )
        if (
            inv.bill_to_contact_id is not None
            or inv.bill_to_organization_id is not None
        ):
            raise ValidationError(
                "Invoice has inconsistent bill-to foreign keys",
                field="invoiceId",
            )
        return
    if inv.bill_to_kind == BillingBillToKind.ORGANIZATION:
        if inv.bill_to_organization_id is None:
            raise ValidationError(
                "Invoice bill-to organization is required before issue",
                field="invoiceId",
            )
        if inv.bill_to_contact_id is not None or inv.bill_to_family_id is not None:
            raise ValidationError(
                "Invoice has inconsistent bill-to foreign keys",
                field="invoiceId",
            )


def _build_bill_to_snapshot(session: Session, inv: CustomerInvoice) -> dict[str, Any]:
    snap: dict[str, Any] = {
        "kind": inv.bill_to_kind.value,
        "display_name": inv.bill_to_display_name,
        "email": inv.bill_to_email,
        "location_text": inv.bill_to_location_text,
        "snapshot_at": datetime.now(UTC).isoformat(),
    }
    if inv.bill_to_kind == BillingBillToKind.CONTACT and inv.bill_to_contact_id:
        c = session.get(Contact, inv.bill_to_contact_id)
        if c:
            snap["contact"] = {
                "id": str(c.id),
                "first_name": c.first_name,
                "last_name": c.last_name,
                "email": c.email,
            }
    elif inv.bill_to_kind == BillingBillToKind.FAMILY and inv.bill_to_family_id:
        fam = session.get(Family, inv.bill_to_family_id)
        if fam:
            snap["family"] = {"id": str(fam.id), "family_name": fam.family_name}
    elif (
        inv.bill_to_kind == BillingBillToKind.ORGANIZATION
        and inv.bill_to_organization_id
    ):
        org = session.get(Organization, inv.bill_to_organization_id)
        if org:
            snap["organization"] = {"id": str(org.id), "name": org.name}
    return snap


def issue_draft_invoice(
    session: Session,
    inv: CustomerInvoice,
    *,
    user_sub: str,
    request_id: str | None,
    create_pending_payment: bool = True,
    display_name_override: str | None = None,
    refresh_pdf: bool = True,
) -> CustomerPayment | None:
    """Issue a draft invoice inside the caller's transaction.

    ``create_pending_payment`` is false when the caller already recorded the
    inbound payment. ``display_name_override`` replaces the CRM name only for
    a contact bill-to, used when a website booking stored a first name.
    ``refresh_pdf`` is false when the caller renders the PDF after allocating.
    """
    if inv.status != BillingInvoiceStatus.DRAFT:
        raise ValidationError("Invoice is not draft", field="invoiceId")

    _validate_bill_to_fk_for_issue(inv)
    _resolve_bill_to_party_from_invoice_fks(session, inv=inv)
    override = (display_name_override or "").strip()
    if override and inv.bill_to_kind == BillingBillToKind.CONTACT:
        inv.bill_to_display_name = override
    inv.bill_to_snapshot = _build_bill_to_snapshot(session, inv)

    num, seq = next_invoice_number(session)
    inv.invoice_number = num
    inv.invoice_sequence = seq
    inv.status = BillingInvoiceStatus.ISSUED
    inv.issued_at = datetime.now(UTC)
    if inv.invoice_date is None:
        inv.invoice_date, inv.due_date = compute_invoice_snapshot_dates(inv.issued_at)
    else:
        inv.due_date = add_payment_terms(inv.invoice_date)
    session.flush()
    if refresh_pdf:
        refresh_invoice_pdf(session, inv)
    maybe_confirm_enrollments_on_zero_total_invoice_issue(session, inv)
    recompute_invoice_settlement(session, inv)
    if not create_pending_payment:
        return None
    return create_pending_payment_for_issued_invoice(
        session, inv, user_sub=user_sub, request_id=request_id
    )


def _issue_invoice(
    event: Mapping[str, Any],
    invoice_id: UUID,
    *,
    user_sub: str,
    request_id: str | None,
) -> dict[str, Any]:
    with session_with_audit(user_sub, request_id) as session:
        inv = session.get(CustomerInvoice, invoice_id)
        if inv is None:
            raise NotFoundError("CustomerInvoice", str(invoice_id))
        pending_pay = issue_draft_invoice(
            session, inv, user_sub=user_sub, request_id=request_id
        )
        return json_response(
            200,
            {
                "invoiceId": str(inv.id),
                "invoiceNumber": inv.invoice_number,
                "issuedPdfSha256": inv.issued_pdf_sha256,
                "paymentId": str(pending_pay.id) if pending_pay is not None else None,
            },
            event=event,
        )


def _void_invoice(
    event: Mapping[str, Any],
    invoice_id: UUID,
    *,
    user_sub: str,
    request_id: str | None,
) -> dict[str, Any]:
    body = parse_body(event)
    reason = str(body.get("reason") or "").strip()
    if not reason:
        raise ValidationError("reason is required", field="reason")
    with session_with_audit(user_sub, request_id) as session:
        inv = session.get(CustomerInvoice, invoice_id)
        if inv is None:
            raise NotFoundError("CustomerInvoice", str(invoice_id))
        if inv.status == BillingInvoiceStatus.VOID:
            raise ValidationError("Invoice is already void", field="invoiceId")
        if inv.status != BillingInvoiceStatus.ISSUED:
            raise ValidationError(
                "Only issued invoices can be voided", field="invoiceId"
            )
        inv.status = BillingInvoiceStatus.VOID
        inv.voided_at = datetime.now(UTC)
        inv.void_reason = reason[:2000]
        audit = AuditService(session, user_id=user_sub, request_id=request_id)
        audit.log_custom(
            table_name="customer_invoices",
            record_id=inv.id,
            action="VOID_FROM_ISSUED",
            new_values={"reason": inv.void_reason},
        )
        recompute_invoice_settlement(session, inv)
        return json_response(
            200, {"invoiceId": str(inv.id), "status": "void"}, event=event
        )


def _delete_draft_invoice(
    event: Mapping[str, Any],
    invoice_id: UUID,
    *,
    user_sub: str,
    request_id: str | None,
) -> dict[str, Any]:
    """Permanently remove a draft invoice and its lines (no issued number)."""
    with session_with_audit(user_sub, request_id) as session:
        inv = session.get(CustomerInvoice, invoice_id)
        if inv is None:
            raise NotFoundError("CustomerInvoice", str(invoice_id))
        if inv.status != BillingInvoiceStatus.DRAFT:
            raise ValidationError(
                "Only draft invoices can be deleted", field="invoiceId"
            )
        alloc_count = session.execute(
            select(func.count())
            .select_from(PaymentAllocation)
            .where(PaymentAllocation.invoice_id == invoice_id)
        ).scalar_one()
        if int(alloc_count or 0) > 0:
            raise ValidationError(
                "Cannot delete invoice with payment allocations",
                field="invoiceId",
            )
        audit = AuditService(session, user_id=user_sub, request_id=request_id)
        audit.log_custom(
            table_name="customer_invoices",
            record_id=inv.id,
            action="DELETE_DRAFT",
            old_values={"status": inv.status.value},
        )
        session.delete(inv)
        session.flush()
        return json_response(
            200,
            {"invoiceId": str(invoice_id), "deleted": True},
            event=event,
        )


def _validate_to_email(to_email: str) -> None:
    if "@" not in to_email:
        raise ValidationError("toEmail must be a valid email address", field="toEmail")
    local, _, domain = to_email.partition("@")
    if not local or not domain or "." not in domain:
        raise ValidationError("toEmail must be a valid email address", field="toEmail")


def _parse_to_email_list(raw: str) -> list[str]:
    """Split comma-separated recipient list and validate each address."""
    parts = [p.strip() for p in raw.replace(";", ",").split(",")]
    addresses = [p for p in parts if p != ""]
    if not addresses:
        raise ValidationError("toEmail is required", field="toEmail")
    for addr in addresses:
        _validate_to_email(addr)
    return addresses


def _email_invoice(
    event: Mapping[str, Any],
    invoice_id: UUID,
    *,
    user_sub: str,
    request_id: str | None,
) -> dict[str, Any]:
    body = parse_body(event)
    to_raw = str(body.get("toEmail") or "").strip()
    if not to_raw:
        raise ValidationError("toEmail is required", field="toEmail")
    to_addresses = _parse_to_email_list(to_raw)
    with session_with_audit(user_sub, request_id) as session:
        sent = send_invoice_email(
            session, invoice_id=invoice_id, to_addresses=to_addresses
        )
    if not sent:
        raise ValidationError(
            "Invoice email was not sent",
            field="toEmail",
            status_code=502,
        )
    return json_response(200, {"sent": True}, event=event)
