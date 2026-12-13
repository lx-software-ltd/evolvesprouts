"""Customer previews use the production builders and do not call SES."""

from __future__ import annotations

import importlib.util
import json
import sys
from email import policy
from email.parser import BytesParser
from pathlib import Path

import pytest
from app.mail_previews import kit_previews, mime_previews
from app.services import email as email_service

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
    assert {item.locale for item in issued} == {"en", "zh-HK", "zh-CN"}


def test_sender_matches_production_hello() -> None:
    params = json.loads(_PRODUCTION.read_text(encoding="utf-8"))
    assert params["AuthEmailFromAddress"] == "hello@evolvesprouts.com"
    for item in mime_previews():
        message = BytesParser(policy=policy.default).parsebytes(item.raw)
        assert "hello@evolvesprouts.com" in str(message["From"])
    sign_in = kit_previews()[0]
    assert sign_in.delivery.from_address == params["AuthEmailFromAddress"]
    assert sign_in.message.catalogue_id == "es.auth.sign-in"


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


def _export_main() -> None:
    script = _ROOT / "scripts" / "mail" / "export_previews.py"
    name = "evolvesprouts_export_previews"
    spec = importlib.util.spec_from_file_location(name, script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    module.main()
