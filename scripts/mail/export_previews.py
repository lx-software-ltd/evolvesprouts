"""Write the customer mail previews. This file is the capability probe."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

_SRC = Path(__file__).resolve().parents[2] / "backend" / "src"


def main() -> None:
    added: list[str] = []
    for entry in (str(_SRC / "app"), str(_SRC)):
        if entry not in sys.path:
            sys.path.insert(0, entry)
            added.append(entry)
    try:
        from app.mail_previews import kit_previews, mime_previews
        from mail_kit.preview import export

        out = os.environ.get("MAIL_PREVIEW_OUT", "").strip()
        if not out:
            raise SystemExit("MAIL_PREVIEW_OUT is missing.")
        directory = Path(out)
        export(kit_previews(), directory, product="Evolve Sprouts")
        _add_mime(directory, mime_previews())
    finally:
        for entry in added:
            try:
                sys.path.remove(entry)
            except ValueError:
                pass


def _add_mime(directory: Path, rows: list) -> None:
    manifest_path = directory / "manifest.json"
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    messages = list(payload["messages"])
    seen = {row["file"] for row in messages}
    for item in rows:
        name = f"{item.catalogue_id}--{item.variant}.eml"
        if name in seen:
            raise SystemExit("Two previews share a file name.")
        seen.add(name)
        (directory / name).write_bytes(item.raw)
        messages.append(
            {
                "file": name,
                "catalogue_id": item.catalogue_id,
                "variant": item.variant,
                "locale": item.locale,
                "template": item.template,
                "production_subject": item.production_subject,
            }
        )
    payload["messages"] = messages
    manifest_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
