# ruff: noqa: E402
# isort: skip_file
"""SES email sending helpers."""

from __future__ import annotations

import os
from collections.abc import Iterable
from email import encoders, policy
from email.message import Message
from email.mime.base import MIMEBase
from email.mime.image import MIMEImage
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr, make_msgid

from app.mail_kit_load import ensure_mail_kit

ensure_mail_kit()

from botocore.exceptions import BotoCoreError, ClientError
from mail_kit.model import MailKitError
from mail_kit.subjects import customer_subject
from mail_kit.textutil import clip

from app.services.mail_retry import mail_failure_is_retryable

from app.services.aws_clients import get_ses_client
from app.templates.ses.email_shell import SHELL_LOGO_CID, shell_logo_png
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
    reraise_retryable: bool = False,
) -> bool:
    """Send customer MIME. True only when SES accepts it.

    Building the message and calling SES are both inside the handler, so a
    bad attachment does not raise. ``reraise_retryable`` lets a caller that
    retries see the original throttling or connection error.
    """
    to_list = list(to_addresses)
    try:
        stripped, removed_mark = _strip_subject_marks(subject)
        if removed_mark:
            logger.warning(
                "lx_mail_subject_marks_removed",
                extra={"tag": "lx_mail_subject_marks_removed", "id": catalogue_id},
            )
        safe_subject = customer_subject(stripped)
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
        environment = "production" if is_production() else "staging"
        raw = build_customer_mime(
            source=source,
            to_addresses=to_list,
            subject=safe_subject,
            body_text=body_text,
            body_html=body_html,
            catalogue_id=catalogue_id,
            environment=environment,
            inline_image_cid=inline_image_cid,
            png_bytes=png_bytes,
            inline_filename=inline_filename,
            attachments=attachments,
            from_name=from_name,
            reply_to=reply_to,
        )
        response = get_ses_client().send_raw_email(
            Source=source,
            Destinations=to_list,
            RawMessage={"Data": raw},
        )
    except MailKitError:
        logger.warning(
            "lx_mail_skipped",
            extra={"tag": "lx_mail_skipped", "id": catalogue_id, "reason": "invalid"},
        )
        return False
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
        if reraise_retryable and mail_failure_is_retryable(exc):
            raise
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


def build_customer_mime(
    *,
    source: str,
    to_addresses: Iterable[str],
    subject: str,
    body_text: str,
    body_html: str,
    catalogue_id: str,
    environment: str,
    inline_image_cid: str | None = None,
    png_bytes: bytes | None = None,
    inline_filename: str = "fps-qr.png",
    attachments: Iterable[tuple[str, str, bytes]] | None = None,
    from_name: str = "Evolve Sprouts",
    reply_to: str | None = None,
) -> bytes:
    """Return the MIME bytes ``send_mime_email_with_optional_attachments`` hands to SES."""
    root = _customer_mime(
        body_text=body_text,
        body_html=body_html,
        inline_image_cid=inline_image_cid,
        png_bytes=png_bytes,
        inline_filename=inline_filename,
        attachments=attachments,
    )
    _stamp_customer_headers(
        root,
        source=source,
        from_name=from_name,
        to_list=list(to_addresses),
        subject=subject,
        catalogue_id=catalogue_id,
        reply_to=reply_to or source,
        environment=environment,
    )
    return root.as_bytes()


def _strip_subject_marks(value: str) -> tuple[str, bool]:
    cleaned = "".join(char for char in value if char not in "[]!")
    return cleaned, cleaned != value


def _customer_mime(
    *,
    body_text: str,
    body_html: str,
    inline_image_cid: str | None,
    png_bytes: bytes | None,
    inline_filename: str,
    attachments: Iterable[tuple[str, str, bytes]] | None,
) -> Message:
    alt = MIMEMultipart("alternative")
    alt.attach(MIMEText(body_text, "plain", "utf-8"))
    alt.attach(MIMEText(body_html, "html", "utf-8"))
    images = _inline_images(
        body_html,
        inline_image_cid=inline_image_cid,
        png_bytes=png_bytes,
        inline_filename=inline_filename,
    )
    body_root: Message
    if images:
        related = MIMEMultipart("related")
        related.attach(alt)
        for image in images:
            related.attach(image)
        body_root = related
    else:
        body_root = alt
    file_parts = list(attachments or [])
    if not file_parts:
        return body_root
    root = MIMEMultipart("mixed", policy=policy.SMTP)
    root.attach(body_root)
    for filename, content_type, payload in file_parts:
        root.attach(_attachment_part(filename, content_type, payload))
    return root


def _inline_images(
    body_html: str,
    *,
    inline_image_cid: str | None,
    png_bytes: bytes | None,
    inline_filename: str,
) -> list[MIMEImage]:
    """Header picture first, then any caller image such as the FPS code."""
    images: list[MIMEImage] = []
    if f"cid:{SHELL_LOGO_CID}" in body_html:
        images.append(_inline_png(shell_logo_png(), SHELL_LOGO_CID, "logo.png"))
    if png_bytes:
        images.append(
            _inline_png(
                png_bytes,
                (inline_image_cid or "inline").strip(),
                inline_filename,
            )
        )
    return images


def _inline_png(payload: bytes, cid: str, filename: str) -> MIMEImage:
    image = MIMEImage(payload, _subtype="png")
    image.add_header("Content-ID", f"<{cid}>")
    image.add_header("Content-Disposition", "inline", filename=filename)
    return image


def _attachment_part(filename: str, content_type: str, payload: bytes) -> Message:
    if content_type.lower().strip().startswith("text/calendar"):
        cal_part = MIMEText(payload.decode("utf-8"), "calendar", "utf-8")
        cal_part.set_param("method", "PUBLISH")
        cal_part.add_header("Content-Disposition", "attachment", filename=filename)
        return cal_part
    maintype, _, subtype = content_type.partition("/")
    if not subtype:
        maintype, subtype = "application", "octet-stream"
    bin_part = MIMEBase(maintype, subtype.split(";")[0].strip())
    bin_part.set_payload(payload)
    encoders.encode_base64(bin_part)
    bin_part.add_header("Content-Disposition", "attachment", filename=filename)
    bin_part.add_header("Content-Type", content_type)
    return bin_part


def _stamp_customer_headers(
    root: Message,
    *,
    source: str,
    from_name: str,
    to_list: list[str],
    subject: str,
    catalogue_id: str,
    reply_to: str,
    environment: str,
) -> None:
    domain = source.split("@", 1)[-1] or "localhost"
    message_id = make_msgid(domain=domain)
    root["Subject"] = subject
    root["From"] = formataddr((from_name, source))
    root["To"] = ", ".join(to_list)
    root["Reply-To"] = reply_to
    root["Message-ID"] = message_id
    root["Auto-Submitted"] = "auto-generated"
    root["X-LX-Mail"] = f"{catalogue_id}; env={environment}; id={message_id}"
