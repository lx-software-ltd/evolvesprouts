# Plan: Share the LIKE escape helper

**Status**: Done
**Zone**: yellow

## Goal

This change will replace the nine identical repository copies of the LIKE escape helper with one function in `backend/src/app/db/repositories/base.py`.

## Non-goals

- Do not change `customer_invoice._ilike_pattern`. It returns the escape character as well as the pattern.
- Do not share the Meta and WhatsApp signature checks in this change. That work is `2026-12-12-shared-meta-hub-signature.md`.
- Do not change query shape, escape characters, or seed data.

## Files

- `backend/src/app/db/repositories/base.py`
- `backend/src/app/db/repositories/asset.py`
- `backend/src/app/db/repositories/contact.py`
- `backend/src/app/db/repositories/discount_code.py`
- `backend/src/app/db/repositories/expense.py`
- `backend/src/app/db/repositories/family.py`
- `backend/src/app/db/repositories/location.py`
- `backend/src/app/db/repositories/meta.py`
- `backend/src/app/db/repositories/organization.py`
- `backend/src/app/db/repositories/sales_lead.py`
- `backend/src/app/db/repositories/service.py`
- `backend/src/app/db/repositories/whatsapp.py`
- `scripts/python-file-length-allowlist.txt`
- `tests/test_escape_like_pattern.py`

## Invariants this change preserves

- Backslash is escaped before `%` and `_`.
- The escape character passed to SQLAlchemy stays `\`.
- Search SQL for invoices stays on `customer_invoice._ilike_pattern`.

## Done when

- `pytest tests/test_escape_like_pattern.py tests/test_customer_billing_repositories.py` passes.
- `pre-commit run ruff-format --all-files` and `pre-commit run check-file-length --all-files` pass.
- Allowlist entries for files that shrink are lowered to the new line counts.

## Rollback

Revert the commit. No data migration is involved.

## Open questions

None. The nine function bodies are the same expression.
