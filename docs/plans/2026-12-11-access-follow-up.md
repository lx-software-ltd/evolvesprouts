# Plan: Access follow-up

**Status**: Implemented
**Zone**: red

## Goal

Record the access matrix from the rules at af5ffdf21: the admin authorizer allow-list was admin, manager, and instructor, partner billing required an admin token with billing_enabled, and a user token was GET-only. A failed group rollback logs the target subject and both groups, then returns 503 chained from the rollback error. Partner route existence comes from `PARTNER_ROUTE_TEMPLATES` only. The shared access fixture has one marker, `access_real`, and it means the test installs its own engines.

## Non-goals

Changing which scopes a group holds. Changing CDK. Signing in to the admin site. There is no Cognito session in this environment, so the Permissions discard dialog is not clicked in a browser.

## Files

- `tests/api/test_access_matrix_db.py`
- `tests/conftest.py` and the partner handler tests
- `backend/src/app/access/partner_routes.py`
- `backend/src/app/api/partner/*.py`
- `backend/src/app/access/group_audit.py`

## Invariants this change preserves

Doors stay split. Admin remains every scope in code. A known partner route still checks scopes. A wrong method on a known route stays 405. A caller still cannot change their own group. A database failure that successfully rolls the group back still returns 503 "Could not record the group change".

## Done when

The matrix test derives the before column without `required_scopes` or `SEED_GRANTS`, and a User person GET `/v1/admin/assets` is denied in that column. An unknown partner sub-route returns 404. A failed rollback logs the target and the groups and raises 503 from the rollback error. `access_real` is the only shared-fixture marker.

## Rollback

Revert the commits. Unknown partner paths go back to each handler's own path grammar. A failed group rollback again re-raises the rollback error.

## Open questions

The request on 11 December 2026 asked to apply these review fixes, including the 503 when a group rollback fails. That message is the instruction for this edit. It is not a GitHub review approval, and this pull request still has no approving review.
