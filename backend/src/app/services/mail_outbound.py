# ruff: noqa: E402
# isort: skip_file
"""Hand catalogue messages to SES through the copied mail kit."""

from __future__ import annotations

import os
import sys
from dataclasses import replace
from pathlib import Path
from typing import Any

# The copied kit imports itself as mail_kit. Only this sender adds that path.
_APP_DIR = str(Path(__file__).resolve().parents[1])
if _APP_DIR not in sys.path:
    sys.path.insert(0, _APP_DIR)

from botocore.exceptions import BotoCoreError, ClientError
from mail_kit.model import Delivery, Message
from mail_kit.send import SendResult
from mail_kit.send import submit as kit_submit

from app.services.aws_clients import get_ses_client
from app.utils.deployment import is_production

_STAGING_INBOX = "STAGING_TEST_EMAIL_ADDRESS"


class _SesRawClient:
    """Present the kit's send_email(Content.Raw) shape over SES v1."""

    def __init__(self, ses: Any) -> None:
        self._ses = ses

    def send_email(self, **kwargs: Any) -> dict[str, Any]:
        dest = kwargs.get("Destination") or {}
        recipients = list(dest.get("ToAddresses") or [])
        recipients.extend(dest.get("CcAddresses") or [])
        response = self._ses.send_raw_email(
            Source=kwargs["FromEmailAddress"],
            Destinations=recipients,
            RawMessage={"Data": kwargs["Content"]["Raw"]["Data"]},
        )
        message_id = ""
        if isinstance(response, dict):
            message_id = str(response.get("MessageId") or "")
        return {"MessageId": message_id}


def mail_environment() -> str:
    """Production only when DEPLOYMENT_STAGE is production."""
    return "production" if is_production() else "staging"


def staging_inbox() -> str | None:
    value = os.getenv(_STAGING_INBOX, "").strip()
    return value or None


def deliver(message: Message, delivery: Delivery) -> SendResult:
    """Build and send. A bad message or a SES refusal is a result, never a raise.

    Customer mail outside production goes to STAGING_TEST_EMAIL_ADDRESS, or
    is skipped when that address is unset. Internal mail keeps its recipients.
    """
    production = is_production()
    environment = mail_environment()
    if delivery.environment != environment:
        delivery = replace(delivery, environment=environment)
    try:
        client = _SesRawClient(get_ses_client())
    except (
        BotoCoreError,
        ClientError,
        OSError,
        RuntimeError,
        TypeError,
        ValueError,
    ) as exc:
        return SendResult(
            ok=False,
            skipped="",
            ses_message_id="",
            catalogue_id=message.catalogue_id,
            recipients=0,
            error=type(exc).__name__,
        )
    return kit_submit(
        message,
        delivery,
        client=client,
        production=production,
        staging_to=staging_inbox(),
    )
