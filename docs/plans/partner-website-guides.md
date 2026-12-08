# Plan: Partner website guides

**Status**: Implemented
**Zone**: yellow

## Goal

Let an admin-scope partner token list and retrieve the guides that appear on the public website, and add a new one. A new guide is a public `guide` asset tagged `client_document`, which is the set `GET /v1/assets/free` already shows. Create returns the same presigned upload URL the admin asset create returns. `user` tokens may list and retrieve. They receive 403 on create.

## Non-goals

- A new billing-style flag. Guides follow the existing admin-scope write rule.
- Update, delete, grants, share-link rotation, or file replacement. Those stay on Cognito admin asset routes.
- Exposing invoices, expense files, or other asset types.
- CDK changes. `ANY /v1/partner/{proxy+}` already reaches this Lambda.
- Changing `GET /v1/assets/free`.

## Files

- `backend/src/app/api/partner/guides.py`
- `backend/src/app/api/admin.py`
- `tests/api/test_partner_guides.py`
- `docs/api/partner.yaml`
- `docs/architecture/lambdas.md`
- `docs/architecture/security.md`
- `docs/architecture/decisions.md`
- `docs/architecture/database-schema.md`

## Invariants this change preserves

- Website guides stay public assets of type `guide` with the `client_document` tag.
- Create still seeds the public share-link allowlist and returns a presigned PUT.
- The audit actor for a token create is `api-key:<id>`.
- A guide that is not on the website, including a restricted or untagged asset, is 404 on the partner get route.
- `user` tokens stay read-only.

## Done when

- `pytest tests/api/test_partner_guides.py tests/test_partner_methods.py tests/test_public_free_assets_api.py`
- `pre-commit run ruff` and `ruff-format` on the touched Python files
- `pre-commit run check-file-length`, `check-pii`, `check-yaml`, `check-lambda-docs`, `check-test-focus` on the touched files
- `node scripts/check-cdk-admin-api-routes.mjs`
- `npx --yes @redocly/cli@1.34.11 lint docs/api/partner.yaml`

No seed change. No schema change.

## Rollback

Remove the partner guides route registration and the OpenAPI paths. Guides already created stay in the database.

## Open questions

None. Create forces `asset_type=guide`, `visibility=public`, and `client_tag=client_document` so the new row is in the website library. The caller uploads the file with the returned PUT URL.
