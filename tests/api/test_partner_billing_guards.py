"""Partner billing email and PDF stay fail-closed."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest
from app.api.partner import billing as partner_billing
from app.api.partner import billing_email, billing_idempotency
from app.db.models.enums import BillingBillToKind, BillingInvoiceStatus
from app.exceptions import ConflictError, NotFoundError, ValidationError


class _Session:
    def __init__(self, invoice: object) -> None:
        self.invoice = invoice

    def get(self, _model: object, _key: object) -> object:
        return self.invoice

    def scalars(self, _statement: object) -> list[object]:
        return []


class _SessionCM:
    def __init__(self, invoice: object) -> None:
        self.invoice = invoice

    def __enter__(self) -> _Session:
        return _Session(self.invoice)

    def __exit__(self, *_a: object) -> bool:
        return False


def _invoice(**overrides: object) -> SimpleNamespace:
    values: dict[str, object] = {
        "status": BillingInvoiceStatus.ISSUED,
        "issued_pdf_s3_key": "billing/invoices/issued/example.pdf",
        "bill_to_email": "payer@example.com",
        "bill_to_kind": BillingBillToKind.CONTACT,
        "bill_to_contact_id": None,
        "bill_to_family_id": None,
        "bill_to_organization_id": None,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def _email_event(to_email: str) -> dict[str, Any]:
    return {
        "body": f'{{"toEmail":"{to_email}"}}',
        "headers": {"Content-Type": "application/json"},
    }


def _patch_mail(monkeypatch: pytest.MonkeyPatch, invoice: object) -> list[list[str]]:
    sent: list[list[str]] = []
    monkeypatch.setenv("ASSETS_BUCKET_NAME", "assets-bucket")
    monkeypatch.setenv("CONFIRMATION_EMAIL_FROM_ADDRESS", "billing@example.com")
    monkeypatch.setattr(
        billing_email,
        "session_with_audit",
        lambda *_a, **_k: _SessionCM(invoice),
    )
    monkeypatch.setattr(
        billing_email,
        "send_invoice_email",
        lambda _session, *, invoice_id, to_addresses: sent.append(to_addresses) or True,
    )
    return sent


def test_email_missing_invoice_is_not_found(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _patch_mail(monkeypatch, None)
    with pytest.raises(NotFoundError):
        billing_email.email_issued_invoice(
            _email_event("payer@example.com"),
            uuid4(),
            user_sub="api-key:test",
            request_id="req",
        )


@pytest.mark.parametrize(
    "status",
    [BillingInvoiceStatus.DRAFT, BillingInvoiceStatus.VOID],
)
def test_email_rejects_draft_and_void(
    monkeypatch: pytest.MonkeyPatch, status: BillingInvoiceStatus
) -> None:
    _patch_mail(monkeypatch, _invoice(status=status, issued_pdf_s3_key="kept.pdf"))
    with pytest.raises(ValidationError, match="issued") as caught:
        billing_email.email_issued_invoice(
            _email_event("payer@example.com"),
            uuid4(),
            user_sub="api-key:test",
            request_id="req",
        )
    assert caught.value.status_code == 409


def test_email_rejects_an_address_outside_the_bill_to_party(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _patch_mail(monkeypatch, _invoice())
    with pytest.raises(ValidationError, match="bill-to") as caught:
        billing_email.email_issued_invoice(
            _email_event("other@example.com"),
            uuid4(),
            user_sub="api-key:test",
            request_id="req",
        )
    assert caught.value.status_code == 400


def test_email_sends_when_the_address_is_on_the_invoice(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sent = _patch_mail(monkeypatch, _invoice())
    response = billing_email.email_issued_invoice(
        _email_event("payer@example.com"),
        uuid4(),
        user_sub="api-key:test",
        request_id="req",
    )
    assert response["statusCode"] == 200
    assert sent == [["payer@example.com"]]


def test_email_reports_a_refused_send(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_mail(monkeypatch, _invoice())
    monkeypatch.setattr(billing_email, "send_invoice_email", lambda *_a, **_k: False)
    with pytest.raises(ValidationError, match="not sent") as caught:
        billing_email.email_issued_invoice(
            _email_event("payer@example.com"),
            uuid4(),
            user_sub="api-key:test",
            request_id="req",
        )
    assert caught.value.status_code == 502


def test_pdf_download_does_not_sign_a_missing_preview(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        partner_billing,
        "session_with_audit",
        lambda *_a, **_k: _SessionCM(_invoice(issued_pdf_s3_key="")),
    )

    def _unexpected(**_k: object) -> dict[str, str]:
        raise AssertionError("preview signing should not run")

    monkeypatch.setattr(partner_billing, "generate_download_url", _unexpected)
    with pytest.raises(NotFoundError):
        partner_billing._issued_pdf_download(
            {},
            uuid4(),
            user_sub="api-key:test",
            request_id="req",
        )


def test_reused_idempotency_key_conflicts_when_the_body_differs() -> None:
    row = SimpleNamespace(request_hash="abc", response_status=201, response_body="{}")
    with pytest.raises(ConflictError, match="idempotency_key_reused"):
        billing_idempotency._response_for_existing(row, "other")


def test_in_progress_idempotency_key_conflicts() -> None:
    row = SimpleNamespace(request_hash="abc", response_status=None, response_body=None)
    with pytest.raises(ConflictError, match="idempotency_request_in_progress"):
        billing_idempotency._response_for_existing(row, "abc")


def test_pdf_download_signs_a_stored_key(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []
    monkeypatch.setattr(
        partner_billing,
        "session_with_audit",
        lambda *_a, **_k: _SessionCM(_invoice()),
    )

    def _sign(*, s3_key: str, cache_bust_key: str) -> dict[str, str]:
        seen.append(s3_key)
        assert cache_bust_key
        return {
            "download_url": "https://cdn.example.com/invoice.pdf",
            "expires_at": "2026-12-09T00:00:00+00:00",
        }

    monkeypatch.setattr(partner_billing, "generate_download_url", _sign)
    response = partner_billing._issued_pdf_download(
        {},
        uuid4(),
        user_sub="api-key:test",
        request_id="req",
    )
    assert response["statusCode"] == 200
    assert seen == ["billing/invoices/issued/example.pdf"]
