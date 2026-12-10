"""Server-Timing header for the admin Lambda."""

from __future__ import annotations

import time
from typing import Any


def server_timing_header(
    started_at: float, *, cold: bool, module_loaded_at: float
) -> str:
    """Format handler duration, plus cold-start delay on the first call."""
    handler_ms = (time.monotonic() - started_at) * 1000
    parts = [f"app;dur={handler_ms:.1f}"]
    if cold:
        since_import_ms = (started_at - module_loaded_at) * 1000
        parts.append(f"cold;dur={since_import_ms:.1f}")
    return ", ".join(parts)


def with_server_timing(
    response: dict[str, Any],
    started_at: float,
    *,
    cold: bool,
    module_loaded_at: float,
) -> dict[str, Any]:
    """Attach a Server-Timing header without replacing existing headers."""
    headers = response.get("headers")
    if not isinstance(headers, dict):
        headers = {}
        response["headers"] = headers
    headers["Server-Timing"] = server_timing_header(
        started_at, cold=cold, module_loaded_at=module_loaded_at
    )
    return response
