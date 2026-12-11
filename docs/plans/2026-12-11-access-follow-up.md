# Plan: Access follow-up

**Status**: Implemented
**Zone**: red

## Goal

Record the access matrix from main, including an Admin person, one write for each money scope, and one non-billing read and write for each group. Partner handler tests that seed a key row re-read that row. An unknown partner sub-route is 404 before the scope check, using each handler's own route check. A failed group rollback restores the previous group set, logs the failure, and re-raises it. The Permissions tab already asks before a tab switch with unsaved edits.

## Non-goals

Changing which scopes a group holds. Changing CDK. A signed-in Cognito session is not available in this environment.

## Files

- `tests/api/test_access_matrix_db.py`
- `tests/conftest.py` and the partner handler tests
- `backend/src/app/api/partner/*.py`
- `backend/src/app/access/partner_routes.py`
- `backend/src/app/access/group_audit.py`
- `docs/api/admin.yaml` already documents 409 on `PUT /v1/admin/access-scopes`

## Invariants this change preserves

Doors stay split. Admin remains every scope in code. The only before-to-after difference on the matrix stays an admin key whose `billing_enabled` is false and that now includes partner billing. A known partner route still checks scopes. A wrong method on a known route stays 405.

## Done when

The matrix test records the before column and passes on SQLite. Partner handler tests carry `access_real` and still seed key rows. An unknown partner sub-route returns 404 for a user key POST. A failed rollback is logged and re-raised. `npm run check:admin-api-types` passes. The Permissions tab-switch test passes.

## Rollback

Revert the commits. Unknown partner paths go back to the template list alone. A failed group rollback again raises a service-unavailable error instead of the rollback error.

## Open questions

None. The request on 11 December 2026 asked for these items, including the authorization order and the Cognito rollback, and asked to record that approval.
