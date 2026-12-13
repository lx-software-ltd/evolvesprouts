"""Customer previews use the production builders and do not call SES."""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from email import policy
from email.parser import BytesParser
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from app.mail_previews import MimePreview, kit_previews, mime_previews
from app.services import email as email_service
from app.templates.booking_confirmation_content import BOOKING_ICS_ATTACHED_NOTE

_IDS = (
    "es.contact.received",
    "es.booking.confirmed",
    "es.intro-call.confirmed",
    "es.guide.ready",
    "es.billing.public-invoice",
    "es.billing.issued-invoice",
    "es.auth.sign-in",
)
_ROOT = Path(__file__).resolve().parents[1]
_PRODUCTION = _ROOT / "backend" / "infrastructure" / "params" / "production.json"


def test_export_writes_each_customer_id_without_ses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("ses")

    monkeypatch.setattr(email_service, "get_ses_client", refuse)
    monkeypatch.setenv("MAIL_PREVIEW_OUT", str(tmp_path))
    _export_main()
    payload = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    present = {row["catalogue_id"] for row in payload["messages"]}
    assert present == set(_IDS)
    assert payload["product"] == "Evolve Sprouts"
    assert payload["version"] == 1
    long_rows = [
        row
        for row in payload["messages"]
        if row["catalogue_id"] == "es.booking.confirmed" and row["variant"] == "long"
    ]
    assert len(long_rows) == 1
    for locale in ("en", "zh-HK", "zh-CN"):
        assert any(
            row["catalogue_id"] == "es.contact.received" and row["variant"] == locale
            for row in payload["messages"]
        )
    sign_in = next(
        row for row in payload["messages"] if row["catalogue_id"] == "es.auth.sign-in"
    )
    assert sign_in["variant"] == "en"
    assert sign_in["template"] == "account"


def test_booking_preview_attaches_calendar_and_fps_image() -> None:
    row = next(
        item
        for item in mime_previews()
        if item.catalogue_id == "es.booking.confirmed" and item.variant == "long"
    )
    message = BytesParser(policy=policy.default).parsebytes(row.raw)
    types = [part.get_content_type() for part in message.walk()]
    assert "text/calendar" in types
    assert "image/png" in types
    html = "\n".join(
        part.get_content()
        for part in message.walk()
        if part.get_content_type() == "text/html"
    )
    assert "陶藝" in html
    assert "Northwind Tutors" in html
    assert "alt=" in html
    assert str(message["To"]) == "preview@example.com"
    assert str(message["Subject"]).startswith("[staging] ")
    assert "es.booking.confirmed; env=staging" in str(message["X-LX-Mail"])


def test_invoice_preview_does_not_import_billing() -> None:
    text = (_ROOT / "backend" / "src" / "app" / "mail_previews.py").read_text(
        encoding="utf-8"
    )
    assert "customer_billing" not in text
    assert "customer_invoice_pdf" not in text
    issued = [
        item
        for item in mime_previews()
        if item.catalogue_id == "es.billing.issued-invoice"
    ]
    assert {item.locale for item in issued} == {"en"}
    public = [
        item
        for item in mime_previews()
        if item.catalogue_id == "es.billing.public-invoice"
    ]
    assert {item.locale for item in public} == {"en"}


def test_sender_matches_production_hello() -> None:
    params = json.loads(_PRODUCTION.read_text(encoding="utf-8"))
    assert params["AuthEmailFromAddress"] == "hello@evolvesprouts.com"
    assert params["SupportEmail"] == "support@evolvesprouts.com"
    for item in mime_previews():
        message = BytesParser(policy=policy.default).parsebytes(item.raw)
        assert "hello@evolvesprouts.com" in str(message["From"])
        assert str(message["Reply-To"]) == "hello@evolvesprouts.com"
    sign_in = kit_previews()[0]
    assert sign_in.delivery.from_address == params["AuthEmailFromAddress"]
    assert sign_in.delivery.reply_to == params["SupportEmail"]
    assert sign_in.message.catalogue_id == "es.auth.sign-in"


def test_shell_footer_matches_production_and_stays_on_example_com() -> None:
    thank = {
        "en": "Thank you,<br/>Evolve Sprouts",
        "zh-HK": "謝謝，<br/>Evolve Sprouts",
        "zh-CN": "谢谢，<br/>Evolve Sprouts",
    }
    for item in mime_previews():
        html = _html(item)
        assert "<p>Thank you.</p>" not in html
        assert thank[item.locale] in html
        assert "All rights reserved." in html
        assert "https://example.com/instagram" in html
        assert _hosts(html) <= {"example.com"}
        assert "wa.me" not in html


def test_intro_call_uses_the_booking_title_and_support_address() -> None:
    params = json.loads(_PRODUCTION.read_text(encoding="utf-8"))
    row = next(
        item
        for item in mime_previews()
        if item.catalogue_id == "es.intro-call.confirmed" and item.locale == "en"
    )
    message = BytesParser(policy=policy.default).parsebytes(row.raw)
    html = _html(row)
    plain = _plain(row)
    assert f"mailto:{params['SupportEmail']}" in html
    assert params["SupportEmail"] in plain
    assert f"{params['SupportEmail']}.Questions" not in plain
    calendar = next(
        part.get_content()
        for part in message.walk()
        if part.get_content_type() == "text/calendar"
    )
    assert "Let's talk about your child" in calendar
    assert "Your free 15-minute intro call is confirmed" not in calendar


def test_booking_preview_includes_the_calendar_note() -> None:
    row = next(
        item
        for item in mime_previews()
        if item.catalogue_id == "es.booking.confirmed" and item.variant == "en"
    )
    note = BOOKING_ICS_ATTACHED_NOTE["en"]
    assert note in _html(row)
    assert note in _plain(row)


def test_shell_shows_the_title_and_inlines_the_picture() -> None:
    brand_line = (
        '<p style="margin:0 0 8px;font-size:13px;line-height:1.4;font-weight:600;">'
        "Evolve Sprouts</p>"
    )
    for item in mime_previews():
        html = _html(item)
        assert brand_line not in html
        assert "cid:es-logo" in html
        assert "<h1 " in html
        message = BytesParser(policy=policy.default).parsebytes(item.raw)
        logos = [
            part
            for part in message.walk()
            if (part.get("Content-ID") or "").strip("<>") == "es-logo"
        ]
        assert len(logos) == 1
        assert logos[0].get_content_type() == "image/png"
        payload = logos[0].get_payload(decode=True)
        assert isinstance(payload, bytes) and payload.startswith(b"\x89PNG")


def test_internal_ids_are_absent() -> None:
    present = {item.catalogue_id for item in mime_previews()}
    present.add(kit_previews()[0].message.catalogue_id)
    assert "es.contact.inquiry" not in present
    assert "es.website.recap" not in present
    assert "es.sales.lead-assigned" not in present
    listed = (
        (_ROOT / "scripts" / "mail" / "customer-ids.txt")
        .read_text(encoding="utf-8")
        .split()
    )
    assert listed == list(_IDS)


def _html(item: MimePreview) -> str:
    return _part(item, "text/html")


def _plain(item: MimePreview) -> str:
    return _part(item, "text/plain")


def _part(item: MimePreview, kind: str) -> str:
    message = BytesParser(policy=policy.default).parsebytes(item.raw)
    return "\n".join(
        part.get_content() for part in message.walk() if part.get_content_type() == kind
    )


def _hosts(html: str) -> set[str]:
    found: set[str] = set()
    for raw in re.findall(r"https?://[^\s<>\"']+", html):
        host = urlsplit(raw).hostname
        if host:
            found.add(host.lower())
    return found


def _export_main() -> None:
    script = _ROOT / "scripts" / "mail" / "export_previews.py"
    name = "evolvesprouts_export_previews"
    spec = importlib.util.spec_from_file_location(name, script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    module.main()
