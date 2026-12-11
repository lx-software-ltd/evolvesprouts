"""Fill stored-template placeholders without treating the value as markup."""

from __future__ import annotations

import html


def fill_placeholders(text: str, values: dict[str, str], *, as_html: bool) -> str:
    out = text
    for key, value in values.items():
        cleaned = " ".join(value.split())
        safe = html.escape(cleaned, quote=True) if as_html else cleaned
        out = out.replace("{{" + key + "}}", safe)
    return out
