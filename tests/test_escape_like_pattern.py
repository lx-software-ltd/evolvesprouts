"""LIKE wildcard escaping shared by repository search filters."""

from __future__ import annotations

from app.db.repositories.base import escape_like_pattern


def test_escape_like_pattern_escapes_backslash_before_wildcards() -> None:
    assert escape_like_pattern("50%_off") == "50\\%\\_off"
    assert escape_like_pattern("a\\b") == "a\\\\b"
    assert escape_like_pattern("\\%") == "\\\\\\%"
    assert escape_like_pattern("plain-name") == "plain-name"
    assert escape_like_pattern("") == ""
