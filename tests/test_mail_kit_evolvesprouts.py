"""Evolve Sprouts uses the shared mail rules without logging an address."""

from __future__ import annotations

from email import policy
from email.parser import BytesParser
from typing import Any

from app.auth.passwordless import send_sign_in_email
from app.services.email import send_mime_email_with_optional_attachments
from app.services.mail_notices import send_notice
from app.services.mail_outbound import deliver
from mail_kit.model import Delivery, Headline, Message, Paragraph, Severity, Template


def _capture(monkeypatch: Any) -> dict[str, Any]:
    captured: dict[str, Any] = {}

    class _FakeSes:
        def send_raw_email(self, **kwargs: object) -> dict[str, str]:
            captured["call"] = kwargs
            return {"MessageId": "ses-1"}

    monkeypatch.setattr("app.services.mail_outbound.get_ses_client", lambda: _FakeSes())
    monkeypatch.setattr("app.services.email.get_ses_client", lambda: _FakeSes())
    return captured


def test_sign_in_outside_production_goes_to_the_staging_inbox(monkeypatch: Any) -> None:
    monkeypatch.setenv("DEPLOYMENT_STAGE", "staging")
    monkeypatch.setenv("STAGING_TEST_EMAIL_ADDRESS", "qa@example.com")
    monkeypatch.setenv("SES_FROM_ADDRESS", "hello@example.com")
    monkeypatch.setenv("LOGIN_LINK_BASE_URL", "https://example.com/login")
    captured = _capture(monkeypatch)

    send_sign_in_email("person@example.com", "123456")

    call = captured["call"]
    assert call["Source"] == "hello@example.com"
    assert call["Destinations"] == ["qa@example.com"]
    raw = call["RawMessage"]["Data"]
    root = BytesParser(policy=policy.default).parsebytes(raw)
    assert str(root["Subject"]).startswith("[staging] ")
    assert "123456" in root.get_body(preferencelist=("plain",)).get_content()
    assert "Evolve Sprouts" in str(root["From"])
    assert "es.auth.sign-in" in str(root["X-LX-Mail"])
    assert "person@example.com" not in str(root["To"])


def test_internal_notice_keeps_its_recipient_outside_production(
    monkeypatch: Any,
) -> None:
    monkeypatch.setenv("DEPLOYMENT_STAGE", "staging")
    monkeypatch.delenv("STAGING_TEST_EMAIL_ADDRESS", raising=False)
    captured = _capture(monkeypatch)

    send_notice(
        catalogue_id="es.contact.inquiry",
        area="Contact",
        happened="inquiry from Pat",
        source="no-reply@example.com",
        to=["desk@example.com"],
        quote="Saturday class?",
    )

    call = captured["call"]
    assert call["Destinations"] == ["desk@example.com"]
    assert call["Source"] == "no-reply@example.com"
    raw = call["RawMessage"]["Data"]
    assert b"es.contact.inquiry" in raw
    assert b"[Evolve Sprouts] Contact: inquiry from Pat" in raw


def test_customer_mime_uses_a_bare_source_and_a_display_name(monkeypatch: Any) -> None:
    monkeypatch.setenv("DEPLOYMENT_STAGE", "production")
    captured = _capture(monkeypatch)
    sent = send_mime_email_with_optional_attachments(
        source="hello@example.com",
        to_addresses=["you@example.com"],
        subject="Invoice INV-1",
        body_text="plain",
        body_html="<p>html</p>",
        catalogue_id="es.billing.issued-invoice",
    )
    assert sent is True
    call = captured["call"]
    assert call["Source"] == "hello@example.com"
    root = BytesParser(policy=policy.default).parsebytes(call["RawMessage"]["Data"])
    assert "Evolve Sprouts" in str(root["From"])
    assert "es.billing.issued-invoice" in str(root["X-LX-Mail"])
    assert root["Reply-To"] == "hello@example.com"


def test_deliver_does_not_raise_when_the_client_cannot_be_built(
    monkeypatch: Any,
) -> None:
    def _boom() -> None:
        raise RuntimeError("no credentials")

    monkeypatch.setattr("app.services.mail_outbound.get_ses_client", _boom)
    result = deliver(
        Message(
            catalogue_id="es.sales.lead-assigned",
            template=Template.NOTICE,
            brand="evolvesprouts",
            blocks=(Headline("A lead was assigned to you."), Paragraph("Lead 1")),
            subject="[Evolve Sprouts] Sales: a lead was assigned to you",
            severity=Severity.INFO,
            area="Sales",
        ),
        Delivery(
            from_address="no-reply@example.com",
            from_name="Evolve Sprouts Notices",
            to=("desk@example.com",),
            environment="staging",
        ),
    )
    assert result.ok is False
    assert result.error == "RuntimeError"
