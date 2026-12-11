"""Local booking mail matches the stored SES template for the paths that used it."""

from __future__ import annotations

import html
from typing import Any

from app.templates.booking_confirmation_render import (
    booking_confirmation_template_merge_data,
    render_booking_confirmation_email,
    substitute_shell_placeholders,
)
from app.templates.ses.booking_confirmation import get_ses_template_definitions
from app.templates.transactional_shell_data import (
    merge_transactional_shell_template_data,
)


def _truthy(value: Any) -> bool:
    if value is None or value is False:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    return bool(value)


def _matching_close(template: str, start: int) -> tuple[str, int]:
    depth = 1
    i = start
    while i < len(template):
        if template.startswith("{{{", i):
            i = template.find("}}}", i) + 3
            continue
        if not template.startswith("{{", i):
            i += 1
            continue
        end = template.find("}}", i)
        token = template[i + 2 : end].strip()
        if token.startswith("#"):
            depth += 1
        elif token.startswith("/"):
            depth -= 1
            if depth == 0:
                return template[start:i], end + 2
        i = end + 2
    raise AssertionError("unclosed template block")


def _split_else(body: str) -> tuple[str, str]:
    depth = 0
    i = 0
    while i < len(body):
        if body.startswith("{{{", i):
            i = body.find("}}}", i) + 3
            continue
        if not body.startswith("{{", i):
            i += 1
            continue
        end = body.find("}}", i)
        token = body[i + 2 : end].strip()
        if token.startswith("#"):
            depth += 1
        elif token.startswith("/"):
            depth -= 1
        elif token == "else" and depth == 0:
            return body[:i], body[end + 2 :]
        i = end + 2
    return body, ""


def fill_stored_template(template: str, data: dict[str, Any], *, escape: bool) -> str:
    """Fill the SES Handlebars subset these booking templates use."""
    out: list[str] = []
    i = 0
    while i < len(template):
        if template.startswith("{{{", i):
            end = template.find("}}}", i)
            key = template[i + 3 : end].strip()
            out.append(str(data.get(key) or ""))
            i = end + 3
            continue
        if template.startswith("{{", i):
            end = template.find("}}", i)
            token = template[i + 2 : end].strip()
            i = end + 2
            if token.startswith("#if ") or token.startswith("#unless "):
                kind, key = token.split(None, 1)
                inner, i = _matching_close(template, i)
                yes, no = _split_else(inner)
                cond = _truthy(data.get(key.strip()))
                if kind == "#unless":
                    cond = not cond
                out.append(
                    fill_stored_template(yes if cond else no, data, escape=escape)
                )
                continue
            value = data.get(token, "")
            text = "" if value is None else str(value)
            out.append(html.escape(text, quote=True) if escape else text)
            continue
        nxt = template.find("{{", i)
        if nxt < 0:
            out.append(template[i:])
            break
        out.append(template[i:nxt])
        i = nxt
    return "".join(out)


def _assert_matches_stored_template(**kwargs: Any) -> None:
    locale = str(kwargs["locale"])
    data = booking_confirmation_template_merge_data(
        locale=locale,
        full_name=kwargs["full_name"],
        title=kwargs["title"],
        service_type=kwargs.get("service_type"),
        schedule_date=kwargs.get("schedule_date"),
        schedule_time=kwargs.get("schedule_time"),
        location_name=kwargs.get("location_name"),
        location_address=kwargs.get("location_address"),
        primary_session_iso=kwargs.get("primary_session_iso"),
        booking_system=kwargs.get("booking_system"),
        payment_method_code=kwargs["payment_method"],
        total_amount=kwargs["total_amount"],
        is_pending_payment=kwargs["is_pending_payment"],
        whatsapp_url="https://wa.example/1",
    )
    merged = merge_transactional_shell_template_data(locale=locale, template_data=data)
    subject, html_doc, plain = render_booking_confirmation_email(
        locale=locale,
        full_name=kwargs["full_name"],
        title=kwargs["title"],
        service_type=kwargs.get("service_type"),
        schedule_date=kwargs.get("schedule_date"),
        schedule_time=kwargs.get("schedule_time"),
        location_name=kwargs.get("location_name"),
        location_address=kwargs.get("location_address"),
        primary_session_iso=kwargs.get("primary_session_iso"),
        booking_system=kwargs.get("booking_system"),
        payment_method_code=kwargs["payment_method"],
        total_amount=kwargs["total_amount"],
        is_pending_payment=kwargs["is_pending_payment"],
        whatsapp_url=str(merged.get("whatsapp_url") or ""),
        faq_url=str(merged.get("faq_url") or ""),
        include_fps_qr_image=False,
        attach_calendar_invite_ics=False,
    )
    local_html = substitute_shell_placeholders(html_doc, merged)
    stored = next(
        row
        for row in get_ses_template_definitions()
        if row["TemplateName"] == f"evolvesprouts-booking-confirmation-{locale}"
    )
    assert fill_stored_template(stored["SubjectPart"], merged, escape=False) == subject
    assert fill_stored_template(stored["HtmlPart"], merged, escape=True) == local_html
    assert fill_stored_template(stored["TextPart"], merged, escape=False) == plain


def test_consultation_mail_matches_the_stored_template() -> None:
    _assert_matches_stored_template(
        locale="en",
        full_name="Jane",
        title="Consultation",
        schedule_date=None,
        schedule_time=None,
        location_name="Venue",
        location_address="Hong Kong",
        primary_session_iso="2026-04-10T14:00:00+08:00",
        booking_system="consultation-booking",
        payment_method="stripe",
        total_amount="HK$1.00",
        is_pending_payment=False,
    )


def test_invalid_fps_mail_matches_the_stored_template() -> None:
    _assert_matches_stored_template(
        locale="en",
        full_name="Jane",
        title="Course",
        schedule_date=None,
        schedule_time=None,
        payment_method="fps_qr",
        total_amount="HK$1.00",
        is_pending_payment=True,
    )
