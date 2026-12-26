# Plan: Store the phone region the number belongs to

**Status**: Done
**Zone**: yellow. The public website part of the same pull request is green.

## Goal

A contact's `phone_region` is the region its number belongs to. A Canadian number entered under `+1` is stored as `CA`, not `US`.

Today `validate_phone_fields` returns the region the caller sent. The phone fields offer one entry per calling code, so every `+1` number arrives as `US`. WhatsApp matching and admin phone search derive the region from the number, get `CA`, and miss the contact. The same gap stores a number typed with an international prefix, such as `0044…` under Hong Kong, as a Hong Kong number. Those digits are ambiguous without a `+`, because `001` and `006` are also Hong Kong dialling prefixes, so they are refused instead of guessed.

## Non-goals

- Existing rows. Correcting contacts already stored as `US` needs a data migration, which is red zone.
- The phone columns, the API request shape, and the phone fields' country lists.
- The importers and WhatsApp ingest. They already derive the region from the number.

## Files

- `tests/test_phone_helpers.py`, `tests/test_public_reservations_extended.py`, `tests/test_public_contact_api.py`: tests first.
- `backend/src/app/api/validators.py`: `validate_phone_fields` returns the number's own region and refuses a number with another calling code.
- `docs/architecture/decisions.md`: record the rule.

## Invariants this change preserves

- `phone_region` and `phone_national_number` are set or cleared together.
- `phone_region` is always a two-letter region.
- The digits-only rule and the error fields are unchanged.
- A blank phone on an intro call stays allowed.

## Done when

- `pytest tests/` passes.
- `ruff check` and `pre-commit run ruff-format --all-files` pass.

## Rollback

Revert the pull request. Rows stored as `CA` in the meantime stay valid, because the previous code accepts `CA`.

## Open questions

None. Whether to correct existing rows is a separate decision for the owner.
