"""Import the copied kit, then drop the path that made it importable.

The kit imports itself as ``mail_kit``. Its parent directory is the app
package, which also holds ``config``, ``utils`` and other short names.
Leaving that directory on ``sys.path`` would shadow an installed package.
Once the kit is in ``sys.modules``, the path is removed.
"""

from __future__ import annotations

import sys
from pathlib import Path

_APP_DIR = str(Path(__file__).resolve().parent)
_LOADED = False


def ensure_mail_kit() -> None:
    """Load every kit module. Safe to call more than once."""
    global _LOADED
    if _LOADED:
        return
    inserted = _APP_DIR not in sys.path
    if inserted:
        sys.path.insert(0, _APP_DIR)
    try:
        import mail_kit.brands  # noqa: F401
        import mail_kit.build  # noqa: F401
        import mail_kit.layout  # noqa: F401
        import mail_kit.model  # noqa: F401
        import mail_kit.render  # noqa: F401
        import mail_kit.send  # noqa: F401
        import mail_kit.subjects  # noqa: F401
        import mail_kit.textutil  # noqa: F401
    finally:
        if inserted:
            try:
                sys.path.remove(_APP_DIR)
            except ValueError:
                pass
    _LOADED = True
