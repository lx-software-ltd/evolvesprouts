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

The request on 11 December 2026 asked to apply these review fixes, including the 503 when a group rollback fails. A later message the same day asked to close the findings on 62bb06481 and 97b03b381. Those messages are the instruction for this edit. They are not a GitHub review approval, and this pull request still has no approving review.

## Further findings

- Put `ASSET_DOWNLOAD_LINK_EXPIRY_DAYS` back on the admin Lambda. `INSTRUCTOR_GROUP` and the authorizer `ALLOWED_GROUPS` stay as they are.
- Reuse grant rows and key rows inside one invocation. Clear that cache at the start of the admin handler and after a grid save. Do not keep a process-wide grant cache.
- An unknown partner path is an empty scope tuple, so the scope check denies it. `require_api_token` still re-reads the key, applies the read-only rule, and honours the write kill switch. The gate still returns 404 before that check.
- Group replace adds and removes only admin, manager, and instructor. A federated group is left in place.
- A failed rollback log line starts with `access_integrity` and still returns 503.
- Leaving `/audit` through an in-app link asks before discarding unsaved permission edits.
- Flutter CI does not retry a hash mismatch.
- The SQLite stand-in includes the access-grid revision table and the grant primary key, and a test compares those columns with migration 0094. The `DATABASE_URL` test engine is created once per process. It does not call `get_engine()`, because that forces SSL and the CI Postgres does not speak it.
