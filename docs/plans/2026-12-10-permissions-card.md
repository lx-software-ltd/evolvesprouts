# Plan: Permissions card and group rank

**Status**: Implemented
**Zone**: yellow

## Goal

Show the Permissions grid in the same white record card as API keys, with a search box and rows in A–Z order by label. Refuse a staff-group change when the target's group, or the group being assigned, outranks the caller. The caller also cannot change their own group.

## Non-goals

Changing who may open the Users screen. Disabling or deleting someone above the caller. API key group moves.

## Files

- `apps/admin_web/src/components/admin/audit/permissions-panel.tsx`
- `apps/admin_web/src/components/admin/audit/cognito-users-panel.tsx`
- `apps/admin_web/src/lib/cognito-users-api.ts`
- `apps/admin_web/tests/components/admin/audit/permissions-panel.test.tsx`
- `apps/admin_web/tests/components/admin/audit/cognito-users-panel.test.tsx`
- `backend/src/app/access/catalog.py`
- `backend/src/app/api/admin_cognito_users.py`
- `tests/test_admin_cognito_users_api.py`

## Invariants this change preserves

Admin stays every scope in code and that column stays locked. Doors stay split. A caller can still change a person at the same rank or below, except themselves. Disable and delete of another person stay as they are.

## Done when

`npx vitest run` on the Permissions and Users panel tests passes. `pytest tests/test_admin_cognito_users_api.py` passes. A manager identity receives 403 when changing an admin or assigning Admin. An admin identity can still move another admin.

## Rollback

Revert the commit. The grid returns to the bare table and group changes are limited only by the existing self-change check.

## Open questions

None.
