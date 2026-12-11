# ruff: noqa: E402
# isort: skip_file
"""SES email sending helpers."""

from __future__ import annotations

import os
import sys
from collections.abc import Iterable
from email import encoders, policy
from email.message import Message
from email.mime.base import MIMEBase
from email.mime.image import MIMEImage
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr, make_msgid
from pathlib import Path

_APP_DIR = str(Path(__file__).resolve().parents[1])
if _APP_DIR not in sys.path:
    sys.path.insert(0, _APP_DIR)

from botocore.exceptions import BotoCoreError, ClientError
from mail_kit.model import MailKitError
from mail_kit.subjects import customer_subject
from mail_kit.textutil import clip

from app.services.aws_clients import get_ses_client
from app.utils.deployment import is_production
from app.utils.logging import get_logger

logger = get_logger(__name__)

_STAGING_TEST_EMAIL_ENV = "STAGING_TEST_EMAIL_ADDRESS"


def _maybe_redirect_staging_recipients() -> list[str] | None:
    """If staging redirect is configured, return single-address list; else None."""
    redirect = os.getenv(_STAGING_TEST_EMAIL_ENV, "").strip()
    if not redirect:
        return None
    return [redirect]


def send_mime_email_with_optional_attachments(
    *,
    source: str,
    to_addresses: Iterable[str],
    subject: str,
    body_text: str,
    body_html: str,
    catalogue_id: str,
    inline_image_cid: str | None = None,
    png_bytes: bytes | None = None,
    inline_filename: str = "fps-qr.png",
    attachments: Iterable[tuple[str, str, bytes]] | None = None,
    from_name: str = "Evolve Sprouts",
    reply_to: str | None = None,
) -> bool:
    """Send customer MIME. Does not raise. True only when SES accepts it."""
    to_list = list(to_addresses)
    try:
        safe_subject = customer_subject(_strip_subject_marks(subject))
    except MailKitError:
        logger.warning(
            "lx_mail_skipped",
            extra={"tag": "lx_mail_skipped", "id": catalogue_id, "reason": "invalid"},
        )
        return False
    if not is_production():
        redirected = _maybe_redirect_staging_recipients()
        if redirected is None:
            logger.info(
                "lx_mail_skipped",
                extra={
                    "tag": "lx_mail_skipped",
                    "id": catalogue_id,
                    "reason": "no staging address",
                },
            )
            return False
        to_list = redirected
        safe_subject = clip("[staging] " + safe_subject, 120)
    alt = MIMEMultipart("alternative")
    alt.attach(MIMEText(body_text, "plain", "utf-8"))
    alt.attach(MIMEText(body_html, "html", "utf-8"))

    file_parts = list(attachments or [])

    body_root: Message
    if png_bytes:
        related = MIMEMultipart("related")
        related.attach(alt)
        image = MIMEImage(png_bytes, _subtype="png")
        cid = (inline_image_cid or "inline").strip()
        image.add_header("Content-ID", f"<{cid}>")
        image.add_header("Content-Disposition", "inline", filename=inline_filename)
        related.attach(image)
        body_root = related
    else:
        body_root = alt

    root: Message
    if file_parts:
        root = MIMEMultipart("mixed", policy=policy.SMTP)
        root.attach(body_root)
        for filename, content_type, payload in file_parts:
            ct_lower = content_type.lower().strip()
            part: Message
            if ct_lower.startswith("text/calendar"):
                cal_part = MIMEText(
                    payload.decode("utf-8"),
                    "calendar",
                    "utf-8",
                )
                cal_part.set_param("method", "PUBLISH")
                cal_part.add_header(
                    "Content-Disposition",
                    "attachment",
                    filename=filename,
                )
                part = cal_part
            else:
                maintype, _, subtype = content_type.partition("/")
                if not subtype:
                    maintype, subtype = "application", "octet-stream"
                bin_part = MIMEBase(maintype, subtype.split(";")[0].strip())
                bin_part.set_payload(payload)
                encoders.encode_base64(bin_part)
                bin_part.add_header(
                    "Content-Disposition", "attachment", filename=filename
                )
                bin_part.add_header("Content-Type", content_type)
                part = bin_part
            root.attach(part)
    else:
        root = body_root
    _stamp_customer_headers(
        root,
        source=source,
        from_name=from_name,
        to_list=to_list,
        subject=safe_subject,
        catalogue_id=catalogue_id,
        reply_to=reply_to or source,
    )
    raw_bytes = root.as_bytes()
    try:
        response = get_ses_client().send_raw_email(
            Source=source,
            Destinations=to_list,
            RawMessage={"Data": raw_bytes},
        )
    except (
        BotoCoreError,
        ClientError,
        OSError,
        RuntimeError,
        TypeError,
        ValueError,
    ) as exc:
        logger.error(
            "lx_mail_failed",
            extra={
                "tag": "lx_mail_failed",
                "id": catalogue_id,
                "error": type(exc).__name__,
            },
        )
        return False
    ses_id = ""
    if isinstance(response, dict):
        ses_id = str(response.get("MessageId") or "")
    logger.info(
        "lx_mail_sent",
        extra={
            "tag": "lx_mail_sent",
            "id": catalogue_id,
            "ses": ses_id,
            "to": len(to_list),
        },
    )
    return True


def _strip_subject_marks(value: str) -> str:
    return "".join(char for char in value if char not in "[]!")


def _stamp_customer_headers(
    root: Message,
    *,
    source: str,
    from_name: str,
    to_list: list[str],
    subject: str,
    catalogue_id: str,
    reply_to: str,
) -> None:
    domain = source.split("@", 1)[-1] or "localhost"
    message_id = make_msgid(domain=domain)
    environment = "production" if is_production() else "staging"
    root["Subject"] = subject
    root["From"] = formataddr((from_name, source))
    root["To"] = ", ".join(to_list)
    root["Reply-To"] = reply_to
    root["Message-ID"] = message_id
    root["Auto-Submitted"] = "auto-generated"
    root["X-LX-Mail"] = f"{catalogue_id}; env={environment}; id={message_id}"
