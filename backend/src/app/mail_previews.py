# ruff: noqa: E402
# isort: skip_file
"""Fictional customer previews for the mail-preview action.

Stored templates stay stored templates. Each row is the MIME
``build_customer_mime`` returns for staging. The sign-in row is a kit
message. Nothing here calls SES.
"""

from __future__ import annotations

import base64
import os
import re
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.mail_kit_load import ensure_mail_kit

ensure_mail_kit()

from app.auth.passwordless import build_sign_in_mail
from app.services.email import build_customer_mime
from app.templates.booking_confirmation_content import BOOKING_ICS_ATTACHMENT_FILENAME
from app.templates.booking_confirmation_render import (
    build_booking_confirmation_ics,
    render_booking_confirmation_email,
    render_intro_call_confirmation_email,
    substitute_shell_placeholders,
)
from app.templates.invoice_email_content import DEFAULT_INVOICE_EMAIL_LOCALE
from app.templates.invoice_email_render import render_invoice_email
from app.templates.ses.contact_confirmation import render_contact_confirmation
from app.templates.ses.media_download_link import render_media_download
from app.templates.transactional_shell_data import (
    merge_transactional_shell_template_data,
    resolve_whatsapp_url_for_template,
)
from mail_kit.preview import Preview
from mail_kit.subjects import customer_subject
from mail_kit.textutil import clip

_LOCALES = ("en", "zh-HK", "zh-CN")
_FROM = "hello@evolvesprouts.com"
_FROM_NAME = "Evolve Sprouts"
_SUPPORT = "support@evolvesprouts.com"
_TO = "preview@example.com"
_GUIDE = "https://example.com/guide.pdf"
_PLACE = "https://example.com/place"
_NAME = "Alex Example"
_LONG_NAME = "Alex Example of the Northwind Tutors of the Outer Islands 陶藝家長"
_TITLE = "Saturday clay"
_LONG_TITLE = "Saturday clay and the harbour workshop for the outer islands 陶藝"
# Booking title the intro-call page submits. The calendar file uses this, not the mail subject.
_INTRO_TITLE = {
    "en": "Let's talk about your child, your helper, and what's really happening at home.",
    "zh-CN": "聊聊你的孩子、家佣，以及家里真实发生的事",
    "zh-HK": "傾下你嘅小朋友、家傭，同屋企真正發生緊嘅事",
}
_START = "2026-12-06T02:00:00+00:00"
_END = "2026-12-06T03:00:00+00:00"
_INVOICE = "ES-1042"
_PDF = b"%PDF-1.4\n1 0 obj<</Type/Catalog>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n"
_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)
_URL = re.compile(r"https://[^\s\"'<>]+")
_SHELL_SET = {
    "PUBLIC_WWW_BASE_URL": "https://example.com",
    "PUBLIC_WWW_BUSINESS_PHONE_NUMBER": "+1 555 000 1234",
    "PUBLIC_WWW_INSTAGRAM_URL": "https://instagram.example.com/evolvesprouts",
    "PUBLIC_WWW_LINKEDIN_URL": "https://linkedin.example.com/company/evolve-sprouts",
}
_SHELL_CLEAR = (
    "PUBLIC_WWW_WHATSAPP_URL",
    "NEXT_PUBLIC_WHATSAPP_URL",
    "PUBLIC_WWW_CONFIG_SECRET_ARN",
    "NEXT_PUBLIC_INSTAGRAM_URL",
    "NEXT_PUBLIC_LINKEDIN_URL",
    "NEXT_PUBLIC_BUSINESS_PHONE_NUMBER",
    "NEXT_PUBLIC_BASE_URL",
)
_SHELLS: dict[str, dict[str, str]] = {}


@dataclass(frozen=True)
class MimePreview:
    catalogue_id: str
    variant: str
    locale: str
    template: str
    production_subject: str
    raw: bytes


def kit_previews() -> list[Preview]:
    """Sign-in is the one customer message the kit builds."""
    message, delivery = build_sign_in_mail(
        email="parent@example.com",
        code="000000",
        from_address=_FROM,
        login_link=(
            "https://example.com/sign-in?email=parent%40example.com&code=000000"
        ),
        reply_to=_SUPPORT,
        environment="staging",
    )
    return [Preview(variant="en", message=message, delivery=delivery)]


def mime_previews() -> list[MimePreview]:
    """One default variant per locale the send path uses, plus one long booking."""
    rows: list[MimePreview] = []
    for locale in _LOCALES:
        rows.append(_contact(locale))
        rows.append(_booking(locale, long=False))
        rows.append(_intro(locale))
        rows.append(_guide(locale))
    rows.append(_invoice("es.billing.public-invoice"))
    rows.append(_invoice("es.billing.issued-invoice"))
    rows.append(_booking("en", long=True))
    return rows


@contextmanager
def _fictional_public_site() -> Iterator[None]:
    """Point the shell builder at example.com. Restore the process afterwards."""
    names = (*_SHELL_SET, *_SHELL_CLEAR)
    previous = {name: os.environ.get(name) for name in names}
    os.environ.update(_SHELL_SET)
    for name in _SHELL_CLEAR:
        os.environ.pop(name, None)
    try:
        yield
    finally:
        for name, value in previous.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def _example_url(url: str) -> str:
    """Keep an example.com link. Send every other host to a fictional path."""
    if url.startswith("https://example.com/") or url == "https://example.com":
        return url
    lowered = url.lower()
    if "text=" in lowered:
        return "https://example.com/intro"
    if "instagram" in lowered:
        return "https://example.com/instagram"
    if "linkedin" in lowered:
        return "https://example.com/linkedin"
    if "wa.me" in lowered:
        return "https://example.com/whatsapp"
    return "https://example.com/"


def _shell(locale: str) -> dict[str, str]:
    """The production shell, with every link on example.com."""
    cached = _SHELLS.get(locale)
    if cached is not None:
        return cached
    with _fictional_public_site():
        merged = merge_transactional_shell_template_data(
            locale=locale, template_data={}
        )
        merged["whatsapp_url"] = resolve_whatsapp_url_for_template()
    out: dict[str, str] = {}
    for key, value in merged.items():
        if isinstance(value, str):
            out[key] = _URL.sub(lambda match: _example_url(match.group(0)), value)
    _SHELLS[locale] = out
    return out


def _subjects(subject: str) -> tuple[str, str]:
    production = customer_subject(
        "".join(char for char in subject if char not in "[]!")
    )
    return production, clip("[staging] " + production, 120)


def _mime(
    *,
    catalogue_id: str,
    variant: str,
    locale: str,
    production: str,
    staged: str,
    body_text: str,
    body_html: str,
    attachments: list[tuple[str, str, bytes]] | None = None,
    png_bytes: bytes | None = None,
    inline_image_cid: str | None = None,
) -> MimePreview:
    raw = build_customer_mime(
        source=_FROM,
        to_addresses=[_TO],
        subject=staged,
        body_text=body_text,
        body_html=body_html,
        catalogue_id=catalogue_id,
        environment="staging",
        from_name=_FROM_NAME,
        reply_to=_FROM,
        attachments=attachments,
        png_bytes=png_bytes,
        inline_image_cid=inline_image_cid,
    )
    return MimePreview(
        catalogue_id=catalogue_id,
        variant=variant,
        locale=locale,
        template="transactional",
        production_subject=production,
        raw=raw,
    )


def _filled(html_doc: str, shell: dict[str, str]) -> str:
    return substitute_shell_placeholders(html_doc, shell)


def _contact(locale: str) -> MimePreview:
    shell = _shell(locale)
    subject, html_doc, plain = render_contact_confirmation(
        locale=locale,
        first_name="Alex",
        faq_url=shell["faq_url"],
        whatsapp_url=shell["whatsapp_url"],
    )
    production, staged = _subjects(subject)
    return _mime(
        catalogue_id="es.contact.received",
        variant=locale,
        locale=locale,
        production=production,
        staged=staged,
        body_text=plain,
        body_html=_filled(html_doc, shell),
    )


def _guide(locale: str) -> MimePreview:
    shell = _shell(locale)
    subject, html_doc, plain = render_media_download(
        locale=locale,
        first_name="Alex",
        media_name="Example guide",
        download_url=_GUIDE,
        my_best_auntie_url=shell["my_best_auntie_url"],
        free_intro_call_url=shell["free_intro_call_url"],
    )
    production, staged = _subjects(subject)
    return _mime(
        catalogue_id="es.guide.ready",
        variant=locale,
        locale=locale,
        production=production,
        staged=staged,
        body_text=plain,
        body_html=_filled(html_doc, shell),
    )


def _invoice(catalogue_id: str) -> MimePreview:
    """Both invoice ids send English. ``send_invoice_email`` ignores the caller's locale."""
    locale = DEFAULT_INVOICE_EMAIL_LOCALE
    shell = _shell(locale)
    subject, html_doc, plain = render_invoice_email(
        locale=locale,
        bill_to_name=_NAME,
        invoice_number=_INVOICE,
        invoice_date=date(2026, 12, 1),
        due_date=date(2026, 12, 15),
        total=Decimal("1280.00"),
        balance_due=Decimal("1280.00"),
        currency="HKD",
        is_paid=False,
        whatsapp_url=shell["whatsapp_url"],
        faq_url=shell["faq_url"],
    )
    production, staged = _subjects(subject)
    return _mime(
        catalogue_id=catalogue_id,
        variant=locale,
        locale=locale,
        production=production,
        staged=staged,
        body_text=plain,
        body_html=_filled(html_doc, shell),
        attachments=[(f"invoice-{_INVOICE}.pdf", "application/pdf", _PDF)],
    )


def _intro(locale: str) -> MimePreview:
    shell = _shell(locale)
    subject, html_doc, plain = render_intro_call_confirmation_email(
        locale=locale,
        full_name=_NAME,
        primary_session_iso=_START,
        interested_topics=None,
        whatsapp_url=shell["whatsapp_url"],
        faq_url=shell["faq_url"],
        support_email=_SUPPORT,
    )
    production, staged = _subjects(subject)
    return _mime(
        catalogue_id="es.intro-call.confirmed",
        variant=locale,
        locale=locale,
        production=production,
        staged=staged,
        body_text=plain,
        body_html=_filled(html_doc, shell),
        attachments=_calendar(_INTRO_TITLE[locale]),
    )


def _booking(locale: str, *, long: bool) -> MimePreview:
    shell = _shell(locale)
    title = _LONG_TITLE if long else _TITLE
    name = _LONG_NAME if long else _NAME
    # attach_calendar_invite_ics is the MIME note. Production sets the SES
    # include_calendar_note_* flags on the same send, and this flag is what
    # the HTML the customer receives uses.
    subject, html_doc, plain = render_booking_confirmation_email(
        locale=locale,
        full_name=name,
        title=title,
        schedule_date="6 Dec 2026",
        schedule_time="10:00",
        location_name="Example Harbour" if long else None,
        location_address="1 Example Road" if long else None,
        primary_session_iso=_START,
        primary_session_end_iso=_END,
        payment_method_code="fps_qr",
        total_amount="HKD 1280.00",
        is_pending_payment=True,
        whatsapp_url=shell["whatsapp_url"],
        faq_url=shell["faq_url"],
        include_fps_qr_image=True,
        attach_calendar_invite_ics=True,
        consultation_writing_focus_label="陶藝" if long else None,
        consultation_level_label="Saturday group" if long else None,
        session_slots=[{"start_iso": _START, "end_iso": _END}] if long else None,
        location_url=_PLACE if long else None,
    )
    production, staged = _subjects(subject)
    return _mime(
        catalogue_id="es.booking.confirmed",
        variant="long" if long else locale,
        locale=locale,
        production=production,
        staged=staged,
        body_text=plain,
        body_html=_filled(html_doc, shell),
        attachments=_calendar(title),
        png_bytes=_PNG,
        inline_image_cid="fps_qr",
    )


def _calendar(title: str) -> list[tuple[str, str, bytes]]:
    ics = build_booking_confirmation_ics(
        title=title,
        primary_session_iso=_START,
        primary_session_end_iso=_END,
        location_line="Example Harbour, 1 Example Road",
    )
    if ics is None:
        return []
    return [
        (
            BOOKING_ICS_ATTACHMENT_FILENAME,
            "text/calendar; charset=utf-8; method=PUBLISH",
            ics,
        )
    ]
