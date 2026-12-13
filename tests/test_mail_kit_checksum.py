"""The copied mail kit still matches the SHA256 checksums from lx-software."""

from __future__ import annotations

import hashlib
from pathlib import Path

KIT_DIR = Path(__file__).resolve().parents[1] / "backend" / "src" / "app" / "mail_kit"
CHECKSUMS = KIT_DIR.parent / "mail_kit.sha256"
KIT_FILES = (
    "__init__.py",
    "model.py",
    "brands.py",
    "textutil.py",
    "subjects.py",
    "layout.py",
    "render.py",
    "build.py",
    "send.py",
    "preview.py",
)


def test_mail_kit_copy_matches_checksums() -> None:
    listed = _load_checksums()
    assert tuple(listed) == KIT_FILES
    for name, expected in listed.items():
        digest = hashlib.sha256((KIT_DIR / name).read_bytes()).hexdigest()
        assert digest == expected, name


def _load_checksums() -> dict[str, str]:
    rows: dict[str, str] = {}
    for line in CHECKSUMS.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        digest, name = line.split()
        rows[name] = digest
    return rows
