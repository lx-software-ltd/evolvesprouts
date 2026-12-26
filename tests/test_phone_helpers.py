"""Tests for phone validation, formatting, and admin contact search predicates."""

from __future__ import annotations

import pytest

from app.api.admin_validators import validate_phone_fields, validate_phone_region
from app.db.repositories.contact import _phone_search_predicates
from app.exceptions import ValidationError
from app.utils.phone import (
    country_calling_codes_longest_first,
    format_phone_e164,
    format_phone_international,
    strip_phone_search_term,
    try_parse_international_digit_string,
)


def test_validate_phone_region_uppercases() -> None:
    assert validate_phone_region(" hk ") == "HK"


def test_validate_phone_region_invalid() -> None:
    with pytest.raises(ValidationError):
        validate_phone_region("XX")


def test_validate_phone_fields_hk() -> None:
    r, n = validate_phone_fields("HK", "91234567")
    assert r == "HK"
    assert n == "91234567"


@pytest.mark.parametrize(
    ("entered_region", "entered_number", "stored"),
    [
        ("US", "4165550123", ("CA", "4165550123")),
        ("US", "14165550123", ("CA", "4165550123")),
        ("CA", "4165550123", ("CA", "4165550123")),
        ("CA", "2125550123", ("US", "2125550123")),
        ("US", "2125550123", ("US", "2125550123")),
        ("SG", "81234567", ("SG", "81234567")),
        ("HK", "85291234567", ("HK", "91234567")),
    ],
)
def test_validate_phone_fields_returns_the_region_the_number_belongs_to(
    entered_region: str, entered_number: str, stored: tuple[str, str]
) -> None:
    assert validate_phone_fields(entered_region, entered_number) == stored


@pytest.mark.parametrize(
    ("region", "number"),
    [
        pytest.param("HK", "41234567", id="not-assigned-in-hong-kong"),
        pytest.param("HK", "00447911123456", id="another-calling-code"),
        pytest.param("US", "01180012345678", id="no-country"),
    ],
)
def test_validate_phone_fields_rejects_number_outside_the_region(
    region: str, number: str
) -> None:
    with pytest.raises(ValidationError) as excinfo:
        validate_phone_fields(region, number)
    assert excinfo.value.field == "phone_number"


def test_canadian_contact_is_found_by_its_international_number() -> None:
    stored = validate_phone_fields("US", "4165550123")
    assert try_parse_international_digit_string("14165550123") == stored


def test_validate_phone_fields_rejects_non_digit_input() -> None:
    with pytest.raises(ValidationError):
        validate_phone_fields("HK", "9123 4567")


def test_validate_phone_fields_requires_pair() -> None:
    with pytest.raises(ValidationError):
        validate_phone_fields("HK", None)


def test_format_phone_e164_and_international() -> None:
    assert format_phone_e164("HK", "91234567") == "+85291234567"
    assert format_phone_international("HK", "91234567") is not None


def test_format_phone_e164_accepts_possible_not_only_valid() -> None:
    """Align read-time formatting with migration soft gate (possible numbers)."""
    assert format_phone_e164("HK", "90000000") == "+85290000000"
    assert format_phone_international("HK", "90000000") is not None


def test_strip_phone_search_term() -> None:
    assert strip_phone_search_term(" +852 9123 ") == "+8529123"


def test_try_parse_international_digit_string() -> None:
    out = try_parse_international_digit_string("85291234567")
    assert out is not None
    assert out[0] == "HK"


def test_country_calling_codes_longest_first_order() -> None:
    codes = country_calling_codes_longest_first()
    assert codes[0] >= codes[1]


def test_phone_search_predicates_plus_prefix(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEFAULT_PHONE_REGION", "HK")
    preds = _phone_search_predicates("+8529123")
    assert len(preds) >= 1


def test_phone_search_predicates_short_digits(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEFAULT_PHONE_REGION", "HK")
    preds = _phone_search_predicates("123")
    assert len(preds) == 1
