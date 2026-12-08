# Plan: Partner billing API

**Status**: Implemented
**Zone**: yellow

## Goal

Expose the existing customer-billing operations on `/v1/partner/billing` so an `admin` scope API token can draft and issue invoices, email and void them, record and confirm payments, and allocate those payments. `user` tokens stay GET-only. The router calls the admin billing functions and passes `api-key:<id>` as the audit actor.

## Non-goals

- New invoice, settlement, PDF, or receipt logic.
- Changes to `customer_billing.py`, `customer_invoice_pdf.py`, the API-token authorizer, CDK, or the schema.
- A new API-key scope. Existing `admin` tokens gain these routes.
- CSV export, payment delete, the dashboard bill-to lookup, enrollment writes, and expense mark-paid. Those stay on Cognito admin routes.
- Turning on `ENROLLMENT_AUTO_INVOICE`. Confirming a payment still does not allocate while that flag is false. Callers allocate with `POST /v1/partner/billing/allocations`.

## Files

- `backend/src/app/api/partner/billing.py`
- `backend/src/app/api/admin.py`
- `tests/api/test_partner_billing.py`
- `docs/api/partner.yaml`
- `docs/architecture/lambdas.md`
- `docs/architecture/security.md`
- `docs/architecture/decisions.md`
- `docs/architecture/database-schema.md`

## Invariants this change preserves

- Invoice lifecycle stays draft, issued, or void. Paid remains a derived settlement.
- Issuing a positive uncovered invoice still creates one pending inbound payment and does not allocate it.
- `user` tokens receive 403 on every non-GET partner route, including billing.
- Payment delete, billing export, and the dashboard resolver stay absent from `/v1/partner`.
- Audit `user_id` and `confirmed_by` for token calls are `api-key:<uuid>`.

## Done when

- `pytest tests/api/test_partner_billing.py tests/test_partner_methods.py`
- `pre-commit run ruff-format --all-files`
- `pre-commit run check-file-length --all-files`
- `pre-commit run check-pii --all-files`
- `node scripts/check-cdk-admin-api-routes.mjs`
- `npx --yes @redocly/cli@1.34.11 lint docs/api/partner.yaml`

No seed change. No schema change.

## Rollback

Remove the partner billing route registration and the OpenAPI paths. Issued invoices and payments already written stay in the database.

## Open questions

None. Every current `admin` token gains these writes. Refunds and payment PATCH are included because they use the same payment functions.
