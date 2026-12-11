"""Shared copy and table labels for booking confirmation (SES templates + MIME render)."""

from __future__ import annotations

from typing import Final

# Locales supported by both SES stored templates and the MIME fallback path.
BOOKING_CONFIRMATION_LOCALES: Final[tuple[str, ...]] = ("en", "zh-CN", "zh-HK")

SUBJECT_PREFIX: dict[str, str] = {
    "en": "Booking confirmed: ",
    "zh-CN": "预约确认: ",
    "zh-HK": "預約確認: ",
}
SUBJECT_SUFFIX: Final[str] = ""

HEADER_TITLE: dict[str, str] = {
    "en": "WE RESERVED YOUR SEAT!",
    "zh-CN": "预订已确认",
    "zh-HK": "預訂已確認",
}

TABLE_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "service": "Service",
        "datetime": "Date & time",
        "location": "Location",
        "details": "Details",
        "payment": "Payment method",
        "total": "Total",
    },
    "zh-CN": {
        "service": "服务",
        "datetime": "日期及时间",
        "location": "地点",
        "details": "详情",
        "payment": "付款方式",
        "total": "总额",
    },
    "zh-HK": {
        "service": "服務",
        "datetime": "日期及時間",
        "location": "地點",
        "details": "詳情",
        "payment": "付款方式",
        "total": "總額",
    },
}

PENDING_PAYMENT_NOTE: dict[str, str] = {
    "en": "Your reservation is pending until payment is confirmed.",
    "zh-CN": "在付款确认前，您的预订仍为待处理状态。",
    "zh-HK": "在付款確認前，您的預訂仍為待處理狀態。",
}

FPS_QR_INTRO: dict[str, str] = {
    "en": "Use the FPS QR code below with your banking app to pay.",
    "zh-CN": "请使用下方 FPS 二维码，通过您的银行应用付款。",
    "zh-HK": "請使用下方 FPS 二維碼，透過您的銀行應用程式付款。",
}

FPS_PAYMENT_DISCLAIMER: dict[str, str] = {
    "en": "If you have already completed payment, you can ignore the QR code below.",
    "zh-CN": "若您已完成付款，请忽略下方的二维码。",
    "zh-HK": "若您已完成付款，請忽略下方的二維碼。",
}

# Sub-lines inside the HTML "Details" row (consultation bookings).
DETAILS_WRITING_FOCUS_PREFIX: dict[str, str] = {
    "en": "Focus",
    "zh-CN": "重点",
    "zh-HK": "重點",
}
DETAILS_LEVEL_PREFIX: dict[str, str] = {
    "en": "Level",
    "zh-CN": "级别",
    "zh-HK": "級別",
}

# My Best Auntie — Details row (cohort + service tier; localized prefix still reads Age group).
DETAILS_COHORT_PREFIX: dict[str, str] = {
    "en": "Cohort",
    "zh-CN": "班级",
    "zh-HK": "班級",
}
DETAILS_SERVICE_TIER_PREFIX: dict[str, str] = {
    "en": "Age group",
    "zh-CN": "年龄组",
    "zh-HK": "年齡組",
}

# MBA schedule line ordinals (must match public site locale JSON `groupSessionOrdinals`).
SESSION_ORDINAL_LABELS: dict[str, tuple[str, ...]] = {
    "en": ("First", "Second", "Third", "Fourth", "Fifth"),
    "zh-CN": ("第一节", "第二节", "第三节", "第四节", "第五节"),
    "zh-HK": ("第一節", "第二節", "第三節", "第四節", "第五節"),
}

GROUP_SESSION_LABEL_TEMPLATE: dict[str, str] = {
    "en": "{ordinal} group session: {dateTime}",
    "zh-CN": "{ordinal}小组课：{dateTime}",
    "zh-HK": "{ordinal}小組課：{dateTime}",
}

DIRECTIONS_LINK_LABEL: dict[str, str] = {
    "en": "Get Directions",
    "zh-CN": "获取路线",
    "zh-HK": "獲取路線",
}

# Customer-facing payment method line in confirmation (maps reservation payload codes).
PAYMENT_METHOD_LABELS: dict[str, str] = {
    "fps_qr": "FPS",
    "bank_transfer": "Bank Transfer",
    "stripe": "Credit Card",
}

FREE_TOTAL_LABEL: dict[str, str] = {
    "en": "Free",
    "zh-CN": "免费",
    "zh-HK": "免費",
}

CLOSING_NOTE: dict[str, str] = {
    "en": "We look forward to seeing you! If you have any questions beforehand, we're happy to help.",
    "zh-CN": "期待与您见面！如有任何问题，欢迎随时联系我们。",
    "zh-HK": "期待與您見面！如有任何問題，歡迎隨時聯絡我們。",
}

INTRO_CALL_SHELL_HEADER: dict[str, str] = {
    "en": "YOUR FREE INTRO CALL IS CONFIRMED",
    "zh-CN": "免费介绍通话已确认",
    "zh-HK": "免費介紹通話已確認",
}

INTRO_CALL_CONFIRMATION_SUBJECT: dict[str, str] = {
    "en": "Your free 15-minute intro call is confirmed",
    "zh-CN": "您的免费 15 分钟介绍通话已确认",
    "zh-HK": "您的免費 15 分鐘介紹通話已確認",
}

INTRO_CALL_LEAD_HTML: dict[str, str] = {
    "en": '<p style="margin:0 0 16px;font-size:18px;line-height:1.4;font-weight:600;color:#333333;">Your free 15-minute intro call is confirmed</p>',
    "zh-CN": '<p style="margin:0 0 16px;font-size:18px;line-height:1.4;font-weight:600;color:#333333;">您的免费 15 分钟介绍通话已确认</p>',
    "zh-HK": '<p style="margin:0 0 16px;font-size:18px;line-height:1.4;font-weight:600;color:#333333;">您的免費 15 分鐘介紹通話已確認</p>',
}

INTRO_CALL_TOPICS_LABEL: dict[str, str] = {
    "en": "Anything you want me to know before our call?",
    "zh-CN": "在通话前您想让我了解的内容",
    "zh-HK": "在通話前您想讓我了解的內容",
}

INTRO_CALL_CANCEL_FOOTER_HTML: dict[str, str] = {
    "en": '<p style="margin:0 0 12px;font-size:14px;line-height:1.5;color:#555555;">To cancel or reschedule, reply to this email or message me on WhatsApp.</p>',
    "zh-CN": '<p style="margin:0 0 12px;font-size:14px;line-height:1.5;color:#555555;">如需取消或改期，请直接回复此邮件或通过 WhatsApp 联系我。</p>',
    "zh-HK": '<p style="margin:0 0 12px;font-size:14px;line-height:1.5;color:#555555;">如需取消或改期，請直接回覆此電郵或透過 WhatsApp 聯絡我。</p>',
}

INTRO_CALL_CANCEL_FOOTER_PLAIN: dict[str, str] = {
    "en": "To cancel or reschedule, reply to this email or message me on WhatsApp.\n\n",
    "zh-CN": "如需取消或改期，请直接回复此邮件或通过 WhatsApp 联系我。\n\n",
    "zh-HK": "如需取消或改期，請直接回覆此電郵或透過 WhatsApp 聯絡我。\n\n",
}

INTRO_CALL_SUPPORT_LINE_HTML: dict[str, str] = {
    "en": '<p style="margin:0 0 16px;font-size:14px;line-height:1.5;color:#555555;">You can also reach us at <a href="mailto:{{support_email}}" style="color:#C84A16;font-weight:600;">{{support_email}}</a>.</p>',
    "zh-CN": '<p style="margin:0 0 16px;font-size:14px;line-height:1.5;color:#555555;">您也可以发送邮件至 <a href="mailto:{{support_email}}" style="color:#C84A16;font-weight:600;">{{support_email}}</a>。</p>',
    "zh-HK": '<p style="margin:0 0 16px;font-size:14px;line-height:1.5;color:#555555;">您亦可發送電郵至 <a href="mailto:{{support_email}}" style="color:#C84A16;font-weight:600;">{{support_email}}</a>。</p>',
}

INTRO_CALL_SUPPORT_LINE_PLAIN: dict[str, str] = {
    "en": "You can also reach us at {support_email}.",
    "zh-CN": "您也可以发送邮件至 {support_email}。",
    "zh-HK": "您亦可發送電郵至 {support_email}。",
}

INTRO_CALL_CONFIRMATION_THANK_YOU_HTML: dict[str, str] = {
    "en": '<p style="margin:0 0 16px;">Thank you — we have reserved your time.</p>',
    "zh-CN": '<p style="margin:0 0 16px;">谢谢，我们已为您预留时间。</p>',
    "zh-HK": '<p style="margin:0 0 16px;">多謝，我們已為您預留時間。</p>',
}

INTRO_CALL_CONFIRMATION_THANK_YOU_PLAIN: dict[str, str] = {
    "en": "Thank you — we have reserved your time.\n",
    "zh-CN": "谢谢，我们已为您预留时间。\n",
    "zh-HK": "多謝，我們已為您預留時間。\n",
}

# Weekday names (Monday first) for intro-call confirmation lines in Asia/Hong_Kong.
INTRO_CALL_WEEKDAY_NAMES: dict[str, tuple[str, ...]] = {
    "en": (
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
        "Sunday",
    ),
    "zh-CN": ("星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"),
    "zh-HK": ("星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"),
}

# HTML: link labels embedded in QUESTIONS_LINE_HTML_PREFIX / SUFFIX (Handlebars URLs).
WHATSAPP_LINK_LABEL: dict[str, str] = {
    "en": "WhatsApp",
    "zh-CN": "WhatsApp",
    "zh-HK": "WhatsApp",
}
FAQ_LINK_LABEL: dict[str, str] = {
    "en": "FAQ",
    "zh-CN": "常见问题",
    "zh-HK": "常見問題",
}

QUESTIONS_LINE_HTML_PREFIX: dict[str, str] = {
    "en": "Questions? Message us on ",
    "zh-CN": "有疑问？请通过 ",
    "zh-HK": "有疑問？請透過 ",
}
QUESTIONS_LINE_HTML_MIDDLE: dict[str, str] = {
    "en": ", or check our ",
    "zh-CN": " 联系我们，或查看 ",
    "zh-HK": " 聯絡我們，或查看 ",
}
QUESTIONS_LINE_HTML_SUFFIX: dict[str, str] = {
    "en": " for quick answers.",
    "zh-CN": " 获取快速解答。",
    "zh-HK": " 獲取快速解答。",
}

# Plain body for MIME render (Python .format).
QUESTIONS_LINE_PLAIN: dict[str, str] = {
    "en": "Questions? Message us on WhatsApp ({whatsapp_url}), or check our FAQ ({faq_url}) for quick answers.",
    "zh-CN": "有疑问？请通过 WhatsApp（{whatsapp_url}）联系我们，或查看常见问题（{faq_url}）获取快速解答。",
    "zh-HK": "有疑問？請透過 WhatsApp（{whatsapp_url}）聯絡我們，或查看常見問題（{faq_url}）獲取快速解答。",
}

# SES TextPart uses Handlebars-style {{placeholders}} (merged with shell + template_data).
QUESTIONS_LINE_TEXT_SES: dict[str, str] = {
    "en": "Questions? Message us on WhatsApp ({{whatsapp_url}}), or check our FAQ ({{faq_url}}) for quick answers.",
    "zh-CN": "有疑问？请通过 WhatsApp（{{whatsapp_url}}）联系我们，或查看常见问题（{{faq_url}}）获取快速解答。",
    "zh-HK": "有疑問？請透過 WhatsApp（{{whatsapp_url}}）聯絡我們，或查看常見問題（{{faq_url}}）獲取快速解答。",
}

# Greeting / thank-you HTML fragments (SES Handlebars); same prose as MIME render.
GREETING_HTML: dict[str, str] = {
    "en": '<p style="margin:0 0 12px;">Hi {{full_name}},</p>',
    "zh-CN": '<p style="margin:0 0 12px;">您好 {{full_name}}，</p>',
    "zh-HK": '<p style="margin:0 0 12px;">您好 {{full_name}}，</p>',
}

THANK_YOU_HTML: dict[str, str] = {
    "en": '<p style="margin:0 0 16px;">Thank you for your booking!</p>',
    "zh-CN": '<p style="margin:0 0 16px;">感谢您的预订！</p>',
    "zh-HK": '<p style="margin:0 0 16px;">多謝您的預訂！</p>',
}

# Plain-text thank-you / sign-off (first line after name block, last lines).
THANK_YOU_PLAIN: dict[str, str] = {
    "en": "Thank you for your booking!\n",
    "zh-CN": "感谢您的预订！\n",
    "zh-HK": "多謝您的預訂！\n",
}

SIGN_OFF_PLAIN: dict[str, str] = {
    "en": "Thank you,\nEvolve Sprouts",
    "zh-CN": "谢谢，\nEvolve Sprouts",
    "zh-HK": "謝謝，\nEvolve Sprouts",
}

# Shown in MIME-rendered email and SES when an .ics attachment is included.
BOOKING_ICS_ATTACHED_NOTE: dict[str, str] = {
    "en": "A calendar invite (.ics) is attached.",
    "zh-CN": "已附上日历邀请（.ics 文件）。",
    "zh-HK": "已附上日曆邀請（.ics 檔案）。",
}

# SES template path (no attachment): remind customers to use the date/time row in their calendar app.
BOOKING_CALENDAR_SES_FALLBACK_HINT: dict[str, str] = {
    "en": "Tip: Add this booking to your calendar using the date and time above.",
    "zh-CN": "提示：请使用上方的日期和时间，在您的日历应用中添加此预约。",
    "zh-HK": "提示：請使用上方的日期和時間，在日曆應用程式中加入此預約。",
}

# RFC 5545 PRODID for generated booking invites (Evolve Sprouts product identifier).
BOOKING_ICS_PRODID: Final[str] = "-//Evolve Sprouts//Booking Confirmation//EN"

BOOKING_ICS_ATTACHMENT_FILENAME: Final[str] = "evolvesprouts-booking.ics"


_SERVICE_TYPE_LABELS: Final[dict[str, dict[str, str]]] = {
    "en": {
        "event": "Event",
        "training-course": "Training Course",
        "consultation": "Consultation",
    },
    "zh-CN": {
        "event": "活动",
        "training-course": "培训课程",
        "consultation": "咨询",
    },
    "zh-HK": {
        "event": "活動",
        "training-course": "培訓課程",
        "consultation": "諮詢",
    },
}


def resolve_service_type_label(loc: str, service_type: str | None) -> str:
    """Localized high-level booking category (event, training-course, consultation).

    ``service_type`` is the Aurora enum value: ``event``, ``training_course``,
    or ``consultation`` (mapped to template label keys).
    """
    raw_in = (service_type or "").strip().lower()
    if raw_in == "training_course":
        raw = "training-course"
    else:
        raw = raw_in
    if not raw:
        return ""
    locale_key = normalize_booking_locale(loc)
    row = _SERVICE_TYPE_LABELS.get(locale_key, _SERVICE_TYPE_LABELS["en"])
    mapped = row.get(raw)
    return mapped.strip() if isinstance(mapped, str) and mapped.strip() else ""


def resolve_service_row_label(loc: str, service_type: str | None, title: str) -> str:
    """Backward-compatible booking title for SES templates using {{service_row_label}}."""
    return (title or "").strip()


def resolve_service_title_label(title: str) -> str:
    """Customer-visible booking title (same as ``title`` in reservation API payloads)."""
    return (title or "").strip()


def normalize_booking_locale(locale: str) -> str:
    return locale if locale in HEADER_TITLE else "en"
