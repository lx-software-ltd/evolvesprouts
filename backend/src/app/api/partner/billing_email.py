"""Partner invoice email: send only when the message will actually go out."""

from __future__ import annotations

import os
from collections.abc import Mapping
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.admin_billing_invoices import _parse_to_email_list
from app.api.admin_request import parse_body
from app.db.audit import session_with_audit
from app.db.models.contact import Contact
from app.db.models.customer_invoice import CustomerInvoice
from app.db.models.enums import BillingBillToKind, BillingInvoiceStatus
from app.db.models.family import FamilyMember
from app.db.models.organization import OrganizationMember
from app.exceptions import NotFoundError, ValidationError
from app.services.customer_billing import send_invoice_email
from app.utils import json_response

_MAX_RECIPIENTS = 10


def email_issued_invoice(
    event: Mapping[str, Any],
    invoice_id: UUID,
    *,
    user_sub: str,
    request_id: str | None,
) -> dict[str, Any]:
    """Email an issued invoice PDF to bill-to addresses only."""
    body = parse_body(event)
    to_raw = str(body.get("toEmail") or "").strip()
    if not to_raw:
        raise ValidationError("toEmail is required", field="toEmail")
    addresses = _parse_to_email_list(to_raw)
    if len(addresses) > _MAX_RECIPIENTS:
        raise ValidationError(
            f"toEmail accepts at most {_MAX_RECIPIENTS} addresses",
            field="toEmail",
        )
    with session_with_audit(user_sub, request_id) as session:
        invoice = session.get(CustomerInvoice, invoice_id)
        if invoice is None:
            raise NotFoundError("CustomerInvoice", str(invoice_id))
        _require_sendable(invoice)
        _require_allowed_recipients(session, invoice, addresses)
        sent = send_invoice_email(
            session, invoice_id=invoice_id, to_addresses=addresses
        )
    if not sent:
        raise ValidationError(
            "Invoice email was not sent",
            field="toEmail",
            status_code=502,
        )
    return json_response(200, {"sent": True}, event=event)


def _require_sendable(invoice: CustomerInvoice) -> None:
    if invoice.status != BillingInvoiceStatus.ISSUED:
        raise ValidationError(
            "Only an issued invoice can be emailed",
            field="invoiceId",
            status_code=409,
        )
    if not (invoice.issued_pdf_s3_key or "").strip():
        raise ValidationError(
            "Invoice has no issued PDF to send",
            field="invoiceId",
            status_code=409,
        )
    if not os.getenv("ASSETS_BUCKET_NAME", "").strip():
        raise ValidationError(
            "Invoice email is not configured",
            field="invoiceId",
            status_code=409,
        )
    if not os.getenv("CONFIRMATION_EMAIL_FROM_ADDRESS", "").strip():
        raise ValidationError(
            "Invoice email is not configured",
            field="invoiceId",
            status_code=409,
        )


def _require_allowed_recipients(
    session: Session, invoice: CustomerInvoice, addresses: list[str]
) -> None:
    allowed = _bill_to_emails(session, invoice)
    if any(address.lower() not in allowed for address in addresses):
        raise ValidationError(
            "toEmail must be an address on the invoice bill-to party",
            field="toEmail",
        )


def _bill_to_emails(session: Session, invoice: CustomerInvoice) -> set[str]:
    emails: set[str] = set()
    _add_email(emails, invoice.bill_to_email)
    if (
        invoice.bill_to_kind == BillingBillToKind.CONTACT
        and invoice.bill_to_contact_id is not None
    ):
        contact = session.get(Contact, invoice.bill_to_contact_id)
        _add_email(emails, getattr(contact, "email", None))
    elif (
        invoice.bill_to_kind == BillingBillToKind.FAMILY
        and invoice.bill_to_family_id is not None
    ):
        rows = session.scalars(
            select(Contact.email)
            .join(FamilyMember, FamilyMember.contact_id == Contact.id)
            .where(FamilyMember.family_id == invoice.bill_to_family_id)
        )
        for email in rows:
            _add_email(emails, email)
    elif (
        invoice.bill_to_kind == BillingBillToKind.ORGANIZATION
        and invoice.bill_to_organization_id is not None
    ):
        rows = session.scalars(
            select(Contact.email)
            .join(
                OrganizationMember,
                OrganizationMember.contact_id == Contact.id,
            )
            .where(
                OrganizationMember.organization_id == invoice.bill_to_organization_id
            )
        )
        for email in rows:
            _add_email(emails, email)
    return emails


def _add_email(emails: set[str], value: object) -> None:
    if not isinstance(value, str):
        return
    cleaned = value.strip().lower()
    if cleaned:
        emails.add(cleaned)
