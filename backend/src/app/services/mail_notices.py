# ruff: noqa: E402
# isort: skip_file
"""Internal notices. Raises when SES does not accept the message."""

from __future__ import annotations

import sys
from pathlib import Path

_APP_DIR = str(Path(__file__).resolve().parents[1])
if _APP_DIR not in sys.path:
    sys.path.insert(0, _APP_DIR)

from mail_kit.model import (
    Delivery,
    Facts,
    Headline,
    Message,
    Paragraph,
    Quote,
    Severity,
    Template,
)
from mail_kit.subjects import internal_subject

from app.services.mail_outbound import deliver

_PRODUCT = "Evolve Sprouts"
_NOTICES = "Evolve Sprouts Notices"


def plain_label(value: str, fallback: str) -> str:
    """Drop brackets so a visitor name can sit in an internal subject."""
    cleaned = "".join(char for char in value if char not in "[]").strip()
    return cleaned or fallback


def send_notice(
    *,
    catalogue_id: str,
    area: str,
    happened: str,
    source: str,
    to: list[str],
    paragraphs: tuple[str, ...] = (),
    facts: tuple[tuple[str, str], ...] = (),
    quote: str = "",
    job_id: str = "",
) -> None:
    """Send one notice to every address in ``to``."""
    sentence = plain_label(happened, "something happened")
    headline = sentence[:1].upper() + sentence[1:]
    if not headline.endswith("."):
        headline = f"{headline}."
    blocks: list[Headline | Paragraph | Facts | Quote] = [Headline(headline)]
    for text in paragraphs:
        if text.strip():
            blocks.append(Paragraph(text))
    if facts:
        blocks.append(Facts(rows=facts))
    if quote.strip():
        blocks.append(Quote(quote.strip()))
    result = deliver(
        Message(
            catalogue_id=catalogue_id,
            template=Template.NOTICE,
            brand="evolvesprouts",
            blocks=tuple(blocks),
            subject=internal_subject(_PRODUCT, area, sentence),
            severity=Severity.INFO,
            area=area,
            job_id=job_id,
        ),
        Delivery(
            from_address=source,
            from_name=_NOTICES,
            to=tuple(to),
            environment="staging",
        ),
    )
    if not result.ok:
        raise RuntimeError(result.error or result.skipped or "mail not sent")
