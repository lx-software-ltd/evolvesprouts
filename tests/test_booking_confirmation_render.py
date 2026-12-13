from __future__ import annotations

from app.templates.booking_confirmation_content import FREE_TOTAL_LABEL
from app.templates.booking_confirmation_render import (
    booking_confirmation_template_merge_data,
    build_booking_confirmation_ics,
    intro_call_confirmation_template_merge_data,
    render_booking_confirmation_email,
    render_intro_call_confirmation_email,
    substitute_shell_placeholders,
)


def test_render_booking_confirmation_zh_cn_includes_labels_and_fps_block() -> None:
    subject, html_doc, plain = render_booking_confirmation_email(
        locale="zh-CN",
        full_name="王敏",
        title="课程 A",
        schedule_date="4月12日",
        schedule_time=None,
        location_name="学习中心",
        location_address="香港中环",
        primary_session_iso="2026-04-12T10:30:00+08:00",
        booking_system="event-booking",
        payment_method_code="fps_qr",
        total_amount="HK$100.00",
        is_pending_payment=True,
        whatsapp_url="https://wa.me/123",
        faq_url="https://site.example/zh-CN/contact-us#contact-us-faq",
        include_fps_qr_image=True,
    )
    assert "预约确认" in subject
    assert "课程 A" in subject
    assert "王敏" in html_doc
    assert "服务" in html_doc
    assert "日期及时间" in html_doc
    assert "地点" in html_doc
    assert "学习中心" in html_doc
    assert "香港中环" in html_doc
    assert "学习中心" in plain
    assert "香港中环" in plain
    assert "付款方式" in html_doc
    assert "FPS" in html_doc
    assert "cid:fps_qr" in html_doc
    assert "若您已完成付款" in html_doc
    assert "<hr " in html_doc
    assert "期待与您见面" in html_doc
    assert "WhatsApp" in html_doc
    assert "常见问题" in html_doc
    assert "付款确认前" in plain
    assert "地点：" in plain
    assert "学习中心" in plain
    assert "期待与您见面" in plain


def test_render_booking_confirmation_service_row_type_and_title() -> None:
    _subject, html_doc, plain = render_booking_confirmation_email(
        locale="en",
        full_name="Pat",
        title="Spring Playdate",
        service_type="event",
        schedule_date=None,
        schedule_time=None,
        primary_session_iso="2026-04-16T18:00:00+08:00",
        booking_system="event-booking",
        payment_method_code="stripe",
        total_amount="HK$50.00",
        is_pending_payment=False,
        whatsapp_url="https://wa.me/x",
        faq_url="https://site.example/en/contact-us#contact-us-faq",
        include_fps_qr_image=False,
    )
    assert "Event" in html_doc
    assert "Spring Playdate" in html_doc
    assert "Service" not in html_doc
    assert "Event: Spring Playdate" in plain


def test_render_booking_confirmation_en_hkt_from_iso() -> None:
    _subject, html_doc, plain = render_booking_confirmation_email(
        locale="en",
        full_name="Pat",
        title="Workshop",
        schedule_date="Apr 16, 2026",
        schedule_time="6:00 pm",
        location_name="Evolve Sprouts",
        location_address="Sheung Wan, Hong Kong",
        primary_session_iso="2026-04-16T18:00:00+08:00",
        booking_system="event-booking",
        payment_method_code="bank_transfer",
        total_amount="HK$50.00",
        is_pending_payment=False,
        whatsapp_url="https://wa.me/x",
        faq_url="https://site.example/en/contact-us#contact-us-faq",
        include_fps_qr_image=False,
    )
    assert "16 April @ 18:00 HKT" in html_doc
    assert "16 April @ 18:00 HKT" in plain
    assert "Evolve Sprouts" in html_doc
    assert "Sheung Wan, Hong Kong" in html_doc


def test_render_booking_confirmation_mba_details_and_skips_for_events() -> None:
    _subject, html_doc, plain = render_booking_confirmation_email(
        locale="en",
        full_name="A",
        title="MBA",
        schedule_date="Apr, 2026",
        schedule_time="ignored when iso",
        location_name="Venue",
        location_address="1 Road, Hong Kong",
        primary_session_iso="2026-04-10T14:00:00+08:00",
        booking_system="my-best-auntie-booking",
        service_tier_label="18-24 months",
        payment_method_code="stripe",
        total_amount="HK$1",
        is_pending_payment=False,
        whatsapp_url="https://wa.me/1",
        faq_url="https://site.example/faq",
        include_fps_qr_image=False,
    )
    assert "Cohort" in html_doc
    assert "Apr, 2026" in html_doc
    assert "Age group" in html_doc
    assert "18-24 months" in html_doc
    assert "First group session:" in html_doc
    assert "10 April @ 14:00 HKT" in html_doc
    assert "Cohort" in plain
    assert "First group session:" in plain
    assert "10 April @ 14:00 HKT" in plain

    _s_wire, html_wire, _plain_wire = render_booking_confirmation_email(
        locale="en",
        full_name="A",
        title="MBA",
        schedule_date="Apr, 2026",
        schedule_time="ignored when iso",
        location_name="Venue",
        location_address="1 Road, Hong Kong",
        primary_session_iso="2026-04-10T14:00:00+08:00",
        booking_system="my-best-auntie-booking",
        service_tier_label="18-24 months",
        payment_method_code="stripe",
        total_amount="HK$1",
        is_pending_payment=False,
        whatsapp_url="https://wa.me/1",
        faq_url="https://site.example/faq",
        include_fps_qr_image=False,
    )
    assert "Cohort" in html_wire
    assert "Apr, 2026" in html_wire
    assert "First group session:" in html_wire

    _s2, html2, _p2 = render_booking_confirmation_email(
        locale="en",
        full_name="A",
        title="Event",
        schedule_date="May 1",
        schedule_time="10:00",
        location_name="X",
        location_address="Y",
        booking_system="event-booking",
        service_tier_label="should-not-show",
        payment_method_code="stripe",
        total_amount="HK$1",
        is_pending_payment=False,
        whatsapp_url="https://wa.me/1",
        faq_url="https://site.example/faq",
        include_fps_qr_image=False,
    )
    assert "Details" not in html2
    assert "Cohort" not in html2


def test_render_booking_confirmation_en_omits_optional_schedule_rows() -> None:
    _subject, html_doc, plain = render_booking_confirmation_email(
        locale="en",
        full_name="Pat",
        title="Workshop",
        schedule_date=None,
        schedule_time=None,
        location_name=None,
        payment_method_code="bank_transfer",
        total_amount="HK$50.00",
        is_pending_payment=False,
        whatsapp_url="https://wa.me/x",
        faq_url="https://site.example/en/contact-us#contact-us-faq",
        include_fps_qr_image=False,
    )
    assert "Date &amp; time" not in html_doc
    assert "Location" not in html_doc
    assert "Bank Transfer" in html_doc
    assert "cid:fps_qr" not in html_doc
    assert "We look forward to seeing you" in html_doc
    assert "FAQ" in html_doc
    assert "Date & time:" not in plain
    assert "Location:" not in plain
    assert "We look forward to seeing you" in plain
    assert "FAQ" in plain


def test_build_booking_confirmation_ics_primary_session_and_location() -> None:
    ics = build_booking_confirmation_ics(
        title="Workshop A",
        primary_session_iso="2026-04-16T10:00:00Z",
        location_line="Venue, Hong Kong",
    )
    assert ics is not None
    text = ics.decode("utf-8")
    assert "BEGIN:VCALENDAR" in text
    assert "BEGIN:VEVENT" in text
    assert "SUMMARY:Workshop A" in text
    assert "LOCATION:Venue\\, Hong Kong" in text
    assert "DTSTART:20260416T100000Z" in text
    assert "DTEND:20260416T110000Z" in text
    assert "UID:" in text
    # RFC 5545 folding inserts CRLF + space; unfold for stable substring checks.
    assert "@evolvesprouts.com" in text.replace("\r\n ", "")


def test_build_booking_confirmation_ics_uses_primary_session_end_iso() -> None:
    ics = build_booking_confirmation_ics(
        title="X",
        primary_session_iso="2026-04-16T10:00:00Z",
        primary_session_end_iso="2026-04-16T11:30:00Z",
        location_line=None,
    )
    assert ics is not None
    assert "DTEND:20260416T113000Z" in ics.decode("utf-8")


def test_build_booking_confirmation_ics_folds_long_utf8_summary_within_octet_limit() -> (
    None
):
    course = "课" * 40
    ics = build_booking_confirmation_ics(
        title=course,
        primary_session_iso="2026-04-16T10:00:00Z",
        location_line=None,
    )
    assert ics is not None
    for raw_line in ics.decode("utf-8").split("\r\n"):
        if not raw_line:
            continue
        assert len(raw_line.encode("utf-8")) <= 75


def test_build_booking_confirmation_ics_returns_none_without_iso() -> None:
    assert (
        build_booking_confirmation_ics(
            title="Y",
            primary_session_iso=None,
            location_line=None,
        )
        is None
    )


def test_build_booking_confirmation_ics_skips_consultation_bookings() -> None:
    assert (
        build_booking_confirmation_ics(
            title="Consultation",
            primary_session_iso="2026-04-12T10:30:00+08:00",
            location_line="HK",
            booking_system="consultation-booking",
        )
        is None
    )


def test_booking_confirmation_template_merge_calendar_fallback_hint() -> None:
    data = booking_confirmation_template_merge_data(
        locale="en",
        full_name="A",
        title="C",
        schedule_date="May 1",
        schedule_time="10:00",
        primary_session_iso=None,
        payment_method_code="stripe",
        total_amount="HK$1",
        is_pending_payment=False,
        whatsapp_url="https://wa.me/1",
    )
    assert data.get("include_calendar_fallback_hint_html") is True
    assert data.get("include_calendar_fallback_hint_plain") is True

    data2 = booking_confirmation_template_merge_data(
        locale="en",
        full_name="A",
        title="C",
        schedule_date="May 1",
        schedule_time="10:00",
        primary_session_iso="2026-05-01T10:00:00+08:00",
        payment_method_code="stripe",
        total_amount="HK$1",
        is_pending_payment=False,
        whatsapp_url="https://wa.me/1",
    )
    assert data2.get("include_calendar_fallback_hint_html") is False
    assert data2.get("include_calendar_fallback_hint_plain") is False


def test_render_booking_confirmation_includes_ics_note_when_flagged() -> None:
    _s, html_doc, plain = render_booking_confirmation_email(
        locale="en",
        full_name="Pat",
        title="Workshop",
        schedule_date=None,
        schedule_time=None,
        location_name=None,
        location_address=None,
        primary_session_iso="2026-04-10T14:00:00+08:00",
        payment_method_code="stripe",
        total_amount="HK$50.00",
        is_pending_payment=False,
        whatsapp_url="https://wa.me/x",
        faq_url="https://site.example/en/contact-us#contact-us-faq",
        include_fps_qr_image=False,
        attach_calendar_invite_ics=True,
    )
    assert "calendar invite" in html_doc.lower()
    assert "ics" in html_doc.lower()
    assert "open it" not in html_doc.lower()
    assert "calendar invite" in plain.lower()
    assert "open it" not in plain.lower()


def test_render_booking_confirmation_mba_zh_cn_uses_localized_ordinals() -> None:
    _s, html_doc, plain = render_booking_confirmation_email(
        locale="zh-CN",
        full_name="王",
        title="课程",
        schedule_date="2026年4月",
        schedule_time="ignored",
        location_name="场地",
        location_address="香港",
        primary_session_iso="2026-04-10T14:00:00+08:00",
        booking_system="my-best-auntie-booking",
        service_tier_label="1-3",
        payment_method_code="stripe",
        total_amount="HK$1",
        is_pending_payment=False,
        whatsapp_url="https://wa.me/1",
        faq_url="https://site.example/faq",
        include_fps_qr_image=False,
        session_slots=[
            {"start_iso": "2026-04-10T14:00:00+08:00"},
            {"start_iso": "2026-05-01T14:00:00+08:00"},
        ],
    )
    assert "第一节" in html_doc
    assert "第二节" in html_doc
    assert "第一节" in plain


def test_render_booking_confirmation_event_multi_part_session_slots() -> None:
    _s, html_doc, plain = render_booking_confirmation_email(
        locale="en",
        full_name="A",
        title="Event",
        schedule_date="ignored",
        schedule_time="ignored",
        location_name="Venue",
        location_address="Hong Kong",
        primary_session_iso="2026-04-10T14:00:00+08:00",
        booking_system="event-booking",
        payment_method_code="stripe",
        total_amount="HK$1",
        is_pending_payment=False,
        whatsapp_url="https://wa.me/1",
        faq_url="https://site.example/faq",
        include_fps_qr_image=False,
        session_slots=[
            {"start_iso": "2026-04-10T14:00:00+08:00"},
            {"start_iso": "2026-05-01T14:00:00+08:00"},
        ],
    )
    assert "10 April @ 14:00 HKT" in html_doc
    assert "1 May @ 14:00 HKT" in html_doc
    assert "10 April @ 14:00 HKT" in plain
    assert "1 May @ 14:00 HKT" in plain


def test_booking_confirmation_merge_data_sets_multiline_flags_for_ses() -> None:
    data = booking_confirmation_template_merge_data(
        locale="en",
        full_name="A",
        title="MBA",
        schedule_date="Apr",
        schedule_time="x",
        location_name="V",
        location_address="Hong Kong",
        primary_session_iso="2026-04-10T14:00:00+08:00",
        booking_system="my-best-auntie-booking",
        payment_method_code="stripe",
        total_amount="HK$1",
        is_pending_payment=False,
        whatsapp_url="https://wa.me/1",
        session_slots=[
            {"start_iso": "2026-04-10T14:00:00+08:00"},
            {"start_iso": "2026-05-01T14:00:00+08:00"},
        ],
        location_url="https://maps.example/x",
    )
    assert data.get("schedule_datetime_plain_multiline") is True
    assert data.get("location_plain_multiline") is True

    data_single = booking_confirmation_template_merge_data(
        locale="en",
        full_name="A",
        title="E",
        schedule_date=None,
        schedule_time=None,
        location_name="V",
        location_address="Hong Kong",
        primary_session_iso="2026-04-16T18:00:00+08:00",
        booking_system="event-booking",
        payment_method_code="stripe",
        total_amount="HK$1",
        is_pending_payment=False,
        whatsapp_url="https://wa.me/1",
    )
    assert "schedule_datetime_plain_multiline" not in data_single
    assert data_single.get("location_plain_multiline") is True


def test_render_booking_confirmation_mba_multi_session_email_lines() -> None:
    _s, html_doc, plain = render_booking_confirmation_email(
        locale="en",
        full_name="A",
        title="MBA",
        schedule_date="Apr, 2026",
        schedule_time="ignored",
        location_name="Venue",
        location_address="Hong Kong",
        primary_session_iso="2026-04-10T14:00:00+08:00",
        booking_system="my-best-auntie-booking",
        service_tier_label="18-24 months",
        payment_method_code="stripe",
        total_amount="HK$1",
        is_pending_payment=False,
        whatsapp_url="https://wa.me/1",
        faq_url="https://site.example/faq",
        include_fps_qr_image=False,
        session_slots=[
            {"start_iso": "2026-04-10T14:00:00+08:00"},
            {"start_iso": "2026-05-01T14:00:00+08:00"},
        ],
    )
    assert "First group session:" in html_doc
    assert "Second group session:" in html_doc
    assert "10 April @ 14:00 HKT" in html_doc
    assert "1 May @ 14:00 HKT" in html_doc
    assert "Second group session:" in plain


def test_render_booking_confirmation_consultation_am_pm_from_iso() -> None:
    _s, html_doc, plain = render_booking_confirmation_email(
        locale="en",
        full_name="Pat",
        title="Consultation",
        schedule_date="Apr 2026",
        schedule_time="ignored",
        location_name="HK",
        location_address="Hong Kong",
        primary_session_iso="2026-04-12T14:30:00+08:00",
        booking_system="consultation-booking",
        payment_method_code="stripe",
        total_amount="HK$100.00",
        is_pending_payment=False,
        whatsapp_url="https://wa.me/x",
        faq_url="https://site.example/faq",
        include_fps_qr_image=False,
    )
    assert "12 April in the afternoon" in html_doc
    assert "12 April in the afternoon" in plain
    assert "calendar invite" not in html_doc.lower()


def test_render_booking_confirmation_location_includes_directions_link() -> None:
    _s, html_doc, plain = render_booking_confirmation_email(
        locale="en",
        full_name="Pat",
        title="Workshop",
        schedule_date=None,
        schedule_time=None,
        location_name="Venue",
        location_address="Sheung Wan, Hong Kong",
        primary_session_iso="2026-04-16T18:00:00+08:00",
        booking_system="event-booking",
        payment_method_code="stripe",
        total_amount="HK$50.00",
        is_pending_payment=False,
        whatsapp_url="https://wa.me/x",
        faq_url="https://site.example/faq",
        include_fps_qr_image=False,
        location_url="https://maps.example/dir",
    )
    assert "Get Directions" in html_doc
    assert 'href="https://maps.example/dir"' in html_doc
    assert "Get Directions: https://maps.example/dir" in plain


def test_render_booking_confirmation_email_free_omits_payment_and_pending() -> None:
    _s, html_doc, plain = render_booking_confirmation_email(
        locale="en",
        full_name="Pat",
        title="Workshop",
        schedule_date=None,
        schedule_time=None,
        location_name=None,
        payment_method_code="free",
        total_amount="HK$0.00",
        is_pending_payment=False,
        whatsapp_url="https://wa.me/x",
        faq_url="https://site.example/faq",
        include_fps_qr_image=False,
        is_free=True,
    )
    assert "Payment method" not in html_doc
    assert "pending until payment" not in html_doc.lower()
    assert FREE_TOTAL_LABEL["en"] in html_doc
    assert "#2C6C25" in html_doc
    assert "Payment method:" not in plain
    assert "pending until payment" not in plain.lower()
    assert FREE_TOTAL_LABEL["en"] in plain


def test_substitute_shell_placeholders_replaces_logo_and_footer() -> None:
    _s, html_doc, _p = render_booking_confirmation_email(
        locale="en",
        full_name="A",
        title="B",
        schedule_date=None,
        schedule_time=None,
        payment_method_code="m",
        total_amount="HK$1",
        is_pending_payment=False,
        whatsapp_url="https://wa.me/1",
        include_fps_qr_image=False,
    )
    out = substitute_shell_placeholders(
        html_doc,
        {
            "logo_url": "https://cdn.example/logo.png",
            "site_home_url": "https://site.example/en/",
            "faq_url": "https://site.example/en/faq",
            "footer_block_html": "<p>Footer</p>",
        },
    )
    assert "cid:es-logo" in out
    assert "https://site.example/en/" in out
    assert "<p>Footer</p>" in out


def test_render_intro_call_confirmation_omits_support_when_email_empty() -> None:
    _subj, html_doc, plain = render_intro_call_confirmation_email(
        locale="en",
        full_name="Pat",
        primary_session_iso="2026-01-15T10:00:00+00:00",
        interested_topics=None,
        whatsapp_url="https://wa.me/1",
        faq_url="",
        support_email="",
    )
    assert 'href="mailto:"' not in html_doc
    assert "You can also reach us at" not in html_doc
    assert "You can also reach us at" not in plain

    merge = intro_call_confirmation_template_merge_data(
        locale="en",
        full_name="Pat",
        primary_session_iso="2026-01-15T10:00:00+00:00",
        interested_topics=None,
        whatsapp_url="https://wa.me/1",
        support_email="",
    )
    assert merge["support_email_line_plain"] == ""
