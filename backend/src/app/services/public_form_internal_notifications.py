"""Internal SES notifications for public website form submissions.

Includes **sales recaps** (contact, media lead, reservation / booking) to
verified emails on the Cognito group named by ``ADMIN_GROUP`` (default ``admin``),
and **contact_inquiry** notifications to ``SUPPORT_EMAIL``. Module name avoids
implying that recaps are an "admin product" concept.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from datetime import UTC, datetime
from decimal import Decimal
from functools import lru_cache
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.services.aws_proxy import AwsProxyError, invoke
from app.services.mail_notices import plain_label, send_notice
from app.services.mail_retry import mail_failure_is_retryable
from app.utils.logging import get_logger, mask_email
from app.utils.phone import format_phone_international
from app.utils.retry import run_with_retry

logger = get_logger(__name__)


def _international_phone_display(payload: Mapping[str, Any], raw_key: str) -> str:
    region = payload.get("phone_region")
    national = payload.get("phone_national_number")
    formatted = format_phone_international(
        region if isinstance(region, str) else None,
        national if isinstance(national, str) else None,
    )
    if formatted:
        return formatted
    raw = str(payload.get(raw_key) or "").strip()
    return raw


# IANA tz database id (e.g. Asia/Hong_Kong). Default matches Evolve Sprouts' primary market.
_DEFAULT_SALES_RECAP_DISPLAY_TIMEZONE = "Asia/Hong_Kong"
_ENV_SALES_RECAP_DISPLAY_TIMEZONE = "SALES_RECAP_DISPLAY_TIMEZONE"

_SIGNUP_INTENT_CONTACT_INQUIRY = "contact_inquiry"
_SIGNUP_INTENT_COMMUNITY_NEWSLETTER = "community_newsletter"
_SIGNUP_INTENT_EVENT_NOTIFICATION = "event_notification"


def _emails_from_list_users_response(response: Mapping[str, Any]) -> list[str]:
    found: list[str] = []
    for user in response.get("Users", []):
        attrs = user.get("Attributes", [])
        if not isinstance(attrs, list):
            continue
        for item in attrs:
            if not isinstance(item, Mapping):
                continue
            if item.get("Name") != "email":
                continue
            value = item.get("Value")
            if isinstance(value, str) and value.strip():
                found.append(value.strip().lower())
    return found


def list_sales_recap_recipient_emails() -> list[str]:
    """Return verified lowercased emails for the Cognito group used as sales recap recipients.

    Uses ``ADMIN_GROUP`` (default ``admin``). Today that group is the admin group; naming
    reflects the **sales recap** purpose rather than a generic admin notification.
    """
    pool_id = os.getenv("COGNITO_USER_POOL_ID", "").strip()
    group = os.getenv("ADMIN_GROUP", "admin").strip() or "admin"
    proxy_arn = os.getenv("AWS_PROXY_FUNCTION_ARN", "").strip()
    if not pool_id or not proxy_arn:
        return []
    emails: list[str] = []
    next_token: str | None = None
    while True:
        params: dict[str, Any] = {
            "UserPoolId": pool_id,
            "GroupName": group,
            "Limit": 60,
        }
        if next_token:
            params["NextToken"] = next_token
        try:
            response = invoke("cognito-idp", "list_users_in_group", params)
        except (AwsProxyError, OSError, RuntimeError, TypeError, ValueError) as exc:
            logger.warning(
                "Failed to list Cognito users for sales recap recipient resolution",
                extra={"error": type(exc).__name__},
            )
            return []
        emails.extend(_emails_from_list_users_response(response))
        next_token = response.get("NextToken")
        if not next_token:
            break
    return sorted(set(emails))


def _source_email() -> str:
    return os.getenv("SES_SENDER_EMAIL", "").strip()


def send_contact_inquiry_support_email(*, payload: Mapping[str, Any]) -> None:
    """Notify SUPPORT_EMAIL for full contact-us (contact_inquiry) submissions only."""
    support = os.getenv("SUPPORT_EMAIL", "").strip()
    source = _source_email()
    if not support or not source:
        logger.warning(
            "Skipping contact-inquiry support email: SUPPORT_EMAIL or SES_SENDER_EMAIL missing"
        )
        return
    first_name = str(payload.get("first_name") or "").strip()
    email = str(payload.get("email_address") or "").strip().lower()
    phone = _international_phone_display(payload, "phone_number")
    message = str(payload.get("message") or "").strip()
    raw_intent = payload.get("signup_intent")
    signup_intent = (
        raw_intent.strip()
        if isinstance(raw_intent, str) and raw_intent.strip()
        else _SIGNUP_INTENT_CONTACT_INQUIRY
    )
    marketing = payload.get("marketing_opt_in")
    locale = str(payload.get("locale") or "").strip() or "(not set)"
    who = plain_label(first_name, "")
    happened = f"inquiry from {who}" if who else "inquiry from a visitor"
    try:
        send_notice(
            catalogue_id="es.contact.inquiry",
            area="Contact",
            happened=happened,
            source=source,
            to=[support],
            paragraphs=(
                "A new contact-us inquiry was submitted via the public website.",
            ),
            facts=(
                ("First name", first_name or "(not set)"),
                ("Email", email or "(not set)"),
                ("Phone", phone or "(not provided)"),
                ("Signup intent", signup_intent),
                ("Marketing opt-in", str(marketing)),
                ("Locale", locale),
            ),
            quote=message,
        )
    except (OSError, RuntimeError, TypeError, ValueError):
        logger.exception(
            "Contact inquiry support email failed",
            extra={"lead_email": mask_email(email)},
        )


@lru_cache(maxsize=16)
def _zoneinfo_for_sales_recap(zone_id: str) -> ZoneInfo:
    """Return ZoneInfo for a valid IANA id (cached; invalid ids must not reach here)."""
    return ZoneInfo(zone_id)


def _sales_recap_display_timezone() -> ZoneInfo:
    """Resolve IANA timezone for formatting **Submitted at** in sales recap bodies."""
    raw = os.getenv(_ENV_SALES_RECAP_DISPLAY_TIMEZONE, "").strip()
    zone_id = raw or _DEFAULT_SALES_RECAP_DISPLAY_TIMEZONE
    try:
        return _zoneinfo_for_sales_recap(zone_id)
    except ZoneInfoNotFoundError:
        logger.warning(
            "Invalid sales recap display timezone, using default",
            extra={
                "env": _ENV_SALES_RECAP_DISPLAY_TIMEZONE,
                "zone_id": zone_id,
                "fallback": _DEFAULT_SALES_RECAP_DISPLAY_TIMEZONE,
            },
        )
        return _zoneinfo_for_sales_recap(_DEFAULT_SALES_RECAP_DISPLAY_TIMEZONE)


def _format_submitted_at_for_recap_display(raw: str) -> str:
    """Format an ISO-like timestamp in the configured display timezone."""
    text = raw.strip()
    if not text:
        return "(not set)"
    normalized = text.replace("Z", "+00:00") if text.endswith("Z") else text
    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError:
        return text
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    tz = _sales_recap_display_timezone()
    local = dt.astimezone(tz)
    abbrev = local.tzname()
    suffix = f" {abbrev}" if abbrev else ""
    return f"{local.strftime('%Y-%m-%d %H:%M:%S')}{suffix}"


def signup_intent_summary(signup_intent: str) -> str:
    if signup_intent == _SIGNUP_INTENT_COMMUNITY_NEWSLETTER:
        return "Community / newsletter signup"
    if signup_intent == _SIGNUP_INTENT_EVENT_NOTIFICATION:
        return "Event notification signup"
    return "Contact inquiry (full form)"


def send_sales_form_recap_email(
    *,
    form_title: str,
    body_lines: list[str],
    required: bool = False,
    retry_transient_failures: bool = False,
) -> None:
    """Send a plain-text sales recap to each address from ``list_sales_recap_recipient_emails``."""
    source = _source_email()
    if not source:
        if required:
            raise RuntimeError("SES_SENDER_EMAIL must be configured")
        logger.warning(
            "Skipping sales form recap: SES_SENDER_EMAIL missing",
            extra={"form": form_title},
        )
        return
    recipients = list_sales_recap_recipient_emails()
    if not recipients:
        if required:
            raise RuntimeError(
                "No sales recap recipients: Cognito group (ADMIN_GROUP) has no verified email addresses"
            )
        logger.warning(
            "Skipping sales form recap: no recipient emails resolved from Cognito",
            extra={"form": form_title},
        )
        return
    title = plain_label(form_title, "a form")
    happened = f"{title} submitted"
    paragraphs = ("\n".join(body_lines).strip(),)
    job_id = title[:80]

    def _send() -> None:
        send_notice(
            catalogue_id="es.website.recap",
            area="Website",
            happened=happened,
            source=source,
            to=recipients,
            paragraphs=paragraphs,
            job_id=job_id,
        )

    def _dispatch_send() -> None:
        if retry_transient_failures:
            run_with_retry(
                _send,
                logger=logger,
                operation_name="ses.send_email.sales_form_recap",
                should_retry=mail_failure_is_retryable,
            )
        else:
            _send()

    if required:
        _dispatch_send()
        return
    try:
        _dispatch_send()
    except (OSError, RuntimeError, TypeError, ValueError):
        logger.exception(
            "Sales form recap email failed",
            extra={"form": form_title, "recipient_count": len(recipients)},
        )


def build_contact_us_recap_lines(*, payload: Mapping[str, Any]) -> list[str]:
    first_name = str(payload.get("first_name") or "").strip()
    email = str(payload.get("email_address") or "").strip()
    phone = _international_phone_display(payload, "phone_number")
    message = str(payload.get("message") or "").strip()
    raw_intent = payload.get("signup_intent")
    signup_intent = (
        raw_intent.strip()
        if isinstance(raw_intent, str) and raw_intent.strip()
        else _SIGNUP_INTENT_CONTACT_INQUIRY
    )
    marketing = payload.get("marketing_opt_in")
    locale = str(payload.get("locale") or "").strip() or "(not set)"
    return [
        f"Form: Contact us ({signup_intent_summary(signup_intent)})",
        "",
        f"First name: {first_name}",
        f"Email: {email}",
        f"Phone: {phone or '(not provided)'}",
        f"Signup intent: {signup_intent}",
        f"Marketing opt-in: {marketing}",
        f"Locale: {locale}",
        "",
        "Message:",
        message,
    ]


def build_media_lead_recap_lines(
    *,
    first_name: str,
    email: str,
    media_name: str,
    resource_key: str,
    submitted_at: str,
    marketing_opt_in: bool,
    locale: str,
) -> list[str]:
    return [
        "Form: Media / free resource download",
        "",
        f"First name: {first_name}",
        f"Email: {email}",
        f"Media: {media_name}",
        f"Resource key: {resource_key}",
        f"Submitted at: {_format_submitted_at_for_recap_display(submitted_at)}",
        f"Marketing opt-in: {marketing_opt_in}",
        f"Locale: {locale}",
    ]


def build_reservation_recap_lines(*, payload: Mapping[str, Any]) -> list[str]:
    phone_display = _international_phone_display(payload, "attendee_phone")
    focus = str(payload.get("consultation_writing_focus_label") or "").strip()
    level = str(payload.get("consultation_level_label") or "").strip()
    topics = str(payload.get("interested_topics") or "").strip()
    question_label = str(payload.get("comments_field_label") or "").strip()
    question_heading = (
        f"Question ({question_label})" if question_label else "Interested topics"
    )
    pm_raw = str(payload.get("payment_method") or "").strip().lower()
    total_raw = payload.get("total_amount")
    try:
        total_is_zero = Decimal(str(total_raw or 0)) == Decimal(0)
    except (ArithmeticError, ValueError):
        total_is_zero = False
    is_free_recap = pm_raw == "free" or total_is_zero
    payment_recap = "Free" if is_free_recap else str(payload.get("payment_method", ""))
    total_recap = "Free" if is_free_recap else str(payload.get("total_amount", ""))
    lines = [
        "Form: Reservation / booking",
        "",
        f"Attendee name: {payload.get('attendee_name', '')}",
        f"Attendee email: {payload.get('attendee_email', '')}",
        f"Telephone: {phone_display or '(not provided)'}",
    ]
    if (payload.get("booking_system") or "").strip().lower() == "intro-call-booking":
        lines.insert(1, "Booking type: Free 15-minute intro call")
    service_tier_recap = str(payload.get("service_tier") or "").strip()
    if service_tier_recap:
        lines.append(f"Child age group: {service_tier_recap}")
    lines.extend(
        [
            f"Title: {payload.get('title', '')}",
            f"Payment method: {payment_recap}",
            f"Total amount: {total_recap}",
        ]
    )
    if payload.get("cohort_date"):
        lines.append(f"Cohort date: {payload['cohort_date']}")
    if payload.get("discount_code"):
        lines.append(f"Discount code: {payload['discount_code']}")
    if payload.get("service_key"):
        lines.append(f"Service key: {payload['service_key']}")
    if payload.get("service_instance_cohort"):
        lines.append(f"Service instance cohort: {payload['service_instance_cohort']}")
    if payload.get("service_instance_slug"):
        lines.append(f"Service instance slug: {payload['service_instance_slug']}")
    if payload.get("booking_system"):
        lines.append(f"Booking system: {payload['booking_system']}")
    loc_name = str(payload.get("location_name") or "").strip()
    loc_addr = str(payload.get("location_address") or "").strip()
    if loc_name or loc_addr:
        lines.append(f"Location: {loc_name or '(not set)'} / {loc_addr or '(not set)'}")
    if payload.get("location_url"):
        lines.append(f"Location URL: {payload['location_url']}")
    if payload.get("primary_session_start_iso"):
        lines.append(f"Primary session start: {payload['primary_session_start_iso']}")
    if payload.get("primary_session_end_iso"):
        lines.append(f"Primary session end: {payload['primary_session_end_iso']}")
    if payload.get("locale"):
        lines.append(f"Locale: {payload['locale']}")
    if "marketing_opt_in" in payload:
        lines.append(f"Marketing opt-in: {payload.get('marketing_opt_in')}")
    if "reservation_pending_until_payment_confirmed" in payload:
        lines.append(
            "Pending until payment confirmed: "
            f"{payload.get('reservation_pending_until_payment_confirmed')}"
        )
    if focus or level:
        lines.append(f"Focus: {focus or '(not set)'}")
        lines.append(f"Level: {level or '(not set)'}")
    stripe_pi = payload.get("stripe_payment_intent_id")
    if stripe_pi:
        lines.append(f"Stripe PaymentIntent ID: {stripe_pi}")
    if payload.get("schedule_date"):
        lines.append(f"Schedule date: {payload['schedule_date']}")
    if payload.get("schedule_time"):
        lines.append(f"Schedule time: {payload['schedule_time']}")
    lines.extend(["", f"{question_heading}:", topics or "(not provided)"])
    return lines
