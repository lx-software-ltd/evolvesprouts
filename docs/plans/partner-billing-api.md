# Plan: Partner billing API

**Status**: Implemented
**Zone**: yellow paths, with a billing-authorization effect that needs an explicit review. The schema change is the migration `0093_partner_bill_guard`.

## Goal

Expose the existing customer-billing operations on `/v1/partner/billing` for an admin API token that has opted in with `billing_enabled`. The router calls the admin billing functions and passes `api-key:<id>` as the audit actor. Writes require `Idempotency-Key`.

## Non-goals

- New invoice, settlement, PDF, or receipt logic inside `customer_billing.py`.
- Changes to the API-token authorizer or CDK. `ANY /v1/partner/{proxy+}` already reaches this Lambda.
- A new API-key scope. The check constraint stays `admin` or `user`.
- Turning on `ENROLLMENT_AUTO_INVOICE`. Confirming a payment still does not allocate while that flag is false. Callers allocate with `POST /v1/partner/billing/allocations`.
- Changing the admin UI email path. That path stays best-effort. The partner email path fails closed.

## Files

- `backend/src/app/api/partner/billing.py`
- `backend/src/app/api/partner/billing_email.py`
- `backend/src/app/api/partner/billing_idempotency.py`
- `backend/src/app/api/admin.py`
- `backend/src/app/api/admin_api_keys.py`
- `backend/src/app/db/models/api_key.py`
- `backend/src/app/db/models/partner_billing_idempotency.py`
- `backend/db/alembic/versions/0093_partner_bill_guard.py`
- `tests/api/test_partner_billing.py`
- `docs/api/partner.yaml`
- `docs/api/admin.yaml`
- `apps/admin_web` API key create form
- `docs/architecture/lambdas.md`
- `docs/architecture/security.md`
- `docs/architecture/decisions.md`
- `docs/architecture/database-schema.md`

## Invariants this change preserves

- Invoice lifecycle stays draft, issued, or void. Paid remains a derived settlement.
- Issuing a positive uncovered invoice still creates one pending inbound payment and does not allocate it.
- Existing API tokens keep `billing_enabled` false, so they do not gain issue, void, refund, confirm, or allocate.
- User tokens receive 403 on every partner billing route, including GET.
- Payment delete, billing export, and the dashboard resolver stay absent from `/v1/partner`.
- Audit `user_id` and `confirmed_by` for token calls are `api-key:<uuid>`.
- Partner PDF download does not upload a preview. Partner email does not report success when nothing was sent.

## Done when

- `pytest tests/api/test_partner_billing.py tests/api/test_partner_billing_guards.py tests/api/test_admin_api_keys.py tests/test_partner_methods.py tests/test_alembic_revision_contract.py`
- `pre-commit run ruff --files` on the touched Python files
- `pre-commit run ruff-format --files` on the touched Python files
- `pre-commit run check-file-length --files` on the touched Python files
- `pre-commit run check-pii --files` on the touched files
- `node scripts/check-cdk-admin-api-routes.mjs`
- `npx --yes @redocly/cli@1.34.11 lint docs/api/partner.yaml`
- Admin web `npm run generate:admin-api-types`, `npm run check:admin-api-types`, and the API keys panel vitest

No seed SQL. `billing_enabled` defaults to false. The idempotency table starts empty.

## Rollback

Revert the route registration and drop migration `0093_partner_bill_guard` (drops `partner_billing_idempotency`, then `api_keys.billing_enabled`). Issued invoices and payments already written stay in the database.

## Open questions

Decided:

- Refunds stay on `POST /v1/partner/billing/payments` with `direction: refund`, behind `billing_enabled` and `Idempotency-Key`.
- Billing is opt-in. A new boolean on `api_keys`, default false, rather than a third scope. Create accepts `billing_enabled: true` only when `scope` is `admin`.
- Every partner billing route, including GET and the enrollment picker, requires that admin token and the flag.
- Partner invoice email returns 404 when the invoice is missing and 409 when it is not issued, has no stored PDF, or mail is not configured. Recipients must already be on the bill-to party. At most 10 addresses.
- Partner PDF GET returns a signed URL only when `issued_pdf_s3_key` is already set.
- Unknown invoice or payment actions return 404 before UUID parsing. A known action with a bad UUID stays 400.
