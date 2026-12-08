# Plan: Partner website guides

**Status**: Implemented
**Zone**: yellow

## Goal

Let an admin-scope partner token list and retrieve the guide slice of the public website library, add a guide, publish it after the file is uploaded, and delete a guide that token created. The website library is every public asset tagged `client_document` (guide, video, pdf, and document). These routes return only `asset_type=guide`. `user` tokens may list and retrieve. They receive 403 on create, publish, and delete.

## Non-goals

- A new billing-style flag. Guides follow the existing admin-scope write rule.
- Update, grants, share-link rotation, file replacement, and delete of assets the token did not create. Those stay on Cognito admin asset routes.
- Exposing invoices, expense files, or other asset types.
- CDK changes. `ANY /v1/partner/{proxy+}` already reaches this Lambda.
- Changing `GET /v1/assets/free`.

## Files

- `backend/src/app/api/partner/guides.py`
- `backend/src/app/db/repositories/asset.py`
- `backend/src/app/api/admin.py`
- `tests/api/test_partner_guides.py`
- `docs/api/partner.yaml`
- `docs/architecture/lambdas.md`
- `docs/architecture/security.md`
- `docs/architecture/decisions.md`
- `docs/architecture/database-schema.md`

## Invariants this change preserves

- A published website guide is a public asset of type `guide` with the `client_document` tag.
- Create stores a restricted guide with no client tag and returns a presigned PUT. Publish sets public visibility, links the tag, and seeds the share-link allowlist after the object is in storage.
- The audit actor for a token create, publish, or delete is `api-key:<id>`.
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

The public library is every public `client_document` asset. Partner routes stay the guide subset so a token cannot publish video, pdf, or document rows through this path.

Create stays unpublished until `POST /v1/partner/guides/{id}/publish` confirms the object with a HEAD. The creating token deletes its own guide with `DELETE /v1/partner/guides/{id}`. Other assets remain 404.

`resource_key` is required on create. The website library shows a download action only when it is set.

Partner uploads accept `application/pdf`, `image/jpeg`, `image/png`, `image/webp`, `image/gif`, `video/mp4`, `video/webm`, and `video/quicktime`. Omitted `content_type` is stored as `application/pdf`.

`AssetRepository.list_client_public_resources` takes an optional `asset_type`. The public website call leaves it unset. The partner list passes `guide`.
