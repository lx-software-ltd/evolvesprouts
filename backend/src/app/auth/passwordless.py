# ruff: noqa: E402
# isort: skip_file
"""Passwordless Cognito custom auth helpers."""

from __future__ import annotations

import logging
import os
import secrets
import string
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from app.mail_kit_load import ensure_mail_kit

ensure_mail_kit()

from mail_kit.model import (
    Action,
    Code,
    Delivery,
    Headline,
    Message,
    Paragraph,
    Template,
)

from app.services.mail_outbound import deliver, mail_environment

logger = logging.getLogger(__name__)


def _build_login_link(base_url: str, email: str, code: str) -> str | None:
    if not base_url:
        return None
    parsed = urlparse(base_url)
    query = dict(parse_qsl(parsed.query))
    query.update({"email": email, "code": code})
    return urlunparse(parsed._replace(query=urlencode(query)))


def _generate_code(length: int = 6) -> str:
    # Use cryptographically secure random for OTP generation
    digits = string.digits
    return "".join(secrets.choice(digits) for _ in range(length))


def build_sign_in_mail(
    *,
    email: str,
    code: str,
    from_address: str,
    login_link: str | None,
    reply_to: str,
    environment: str,
) -> tuple[Message, Delivery]:
    """The message and delivery ``send_sign_in_email`` hands to the kit."""
    blocks: list[Headline | Paragraph | Code | Action] = [
        Headline("Your sign-in code"),
        Paragraph("Use the code below to finish signing in."),
        Code(code),
    ]
    if login_link and login_link.startswith("https://"):
        blocks.append(Action("Sign in", login_link))
    blocks.append(Paragraph("If you did not request this, you can ignore this email."))
    message = Message(
        catalogue_id="es.auth.sign-in",
        template=Template.ACCOUNT,
        brand="evolvesprouts",
        blocks=tuple(blocks),
        subject="Your Evolve Sprouts sign-in link",
        why="because you asked to sign in",
    )
    delivery = Delivery(
        from_address=from_address,
        from_name="Evolve Sprouts",
        to=(email,),
        reply_to=reply_to,
        environment=environment,
    )
    return message, delivery


def send_sign_in_email(email: str, code: str) -> None:
    from_address = os.getenv("SES_FROM_ADDRESS", "")
    if not from_address:
        raise RuntimeError("SES_FROM_ADDRESS is not set")

    login_link = _build_login_link(os.getenv("LOGIN_LINK_BASE_URL", ""), email, code)
    reply_to = os.getenv("SUPPORT_EMAIL", "").strip() or from_address
    message, delivery = build_sign_in_mail(
        email=email,
        code=code,
        from_address=from_address,
        login_link=login_link,
        reply_to=reply_to,
        environment=mail_environment(),
    )
    result = deliver(message, delivery)
    if not result.ok:
        raise RuntimeError(
            result.error or result.skipped or "sign-in mail was not sent"
        )


def build_challenge(code_length: int = 6) -> dict:
    code = _generate_code(length=code_length)
    return {"code": code}
