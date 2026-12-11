# Plan: Audit Users table load crash

**Status**: Implemented
**Zone**: yellow

## Goal

Stop the Audit → Users table from throwing when the list payload includes a
numeric `last_auth_time` that is not a valid epoch, and show Cognito
`created_at` / `updated_at` values that arrive as Python `datetime` strings.

## Non-goals

Auth triggers, CDK, Cognito schema, and authorizers stay untouched. List
pagination and group-rank rules stay as they are.

## Files

- `apps/admin_web/src/components/admin/audit/cognito-users-panel.tsx`
- `apps/admin_web/tests/components/admin/audit/cognito-users-panel.test.tsx`
- `backend/src/app/api/admin_cognito_users.py`
- `backend/src/app/api/admin_users.py`
- `tests/test_admin_cognito_users_api.py`

## Invariants this change preserves

`GET /v1/admin/cognito-users` still returns 200 with `items` and `next_cursor`.
Epoch-second `custom:last_auth_time` still formats with `formatDate`. A missing
timestamp still renders as an em dash. No red-zone paths.

## Done when

`npx vitest run tests/components/admin/audit/cognito-users-panel.test.tsx` in
`apps/admin_web` passes, including a row whose `last_auth_time` is a long digit
string. `pytest tests/test_admin_cognito_users_api.py` passes, including a list
row whose Cognito create date uses a space instead of `T`.

## Rollback

Revert the commit. The table again calls `toISOString()` on every all-digit
timestamp and forwards proxy datetime strings unchanged.

## Open questions

None. Live `GET /v1/admin/cognito-users` already returns 200; the throw is in
the table formatter on the load render path.
