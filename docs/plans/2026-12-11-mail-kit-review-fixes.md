# Plan: Mail kit review fixes

**Status**: Ready
**Zone**: yellow, plus two named red edits the owner asked for: `DEPLOYMENT_STAGE` on the sign-in Lambda in `backend/infrastructure/lib/api-stack.ts`, and a boolean return from `send_invoice_email` in `backend/src/app/services/customer_billing.py`.

## Goal

Close the review of the Evolve Sprouts mail kit. Production sign-in mail reaches the person who asked for it, and a failed send fails the Cognito trigger. An invoice route reports success only when SES accepts the message. Throttled recap and guide mail is retried. Importing the kit does not leave the app directory on the import path. Customer MIME construction cannot raise, and a subject that loses a mark is logged. Booking mail that used to go through the stored template still contains that template's wording.

## Non-goals

- Changing the copied kit bytes or its checksum.
- Invoice PDF rendering.
- New SES identities or a new CDK parameter.

## Files

- `backend/infrastructure/lib/api-stack.ts` — `DEPLOYMENT_STAGE` on the create-auth-challenge function.
- `backend/src/app/auth/passwordless.py` — raise when the sign-in mail is not accepted.
- `backend/src/app/services/customer_billing.py` and the admin and partner invoice routes — return and honour the send result.
- `backend/src/app/services/mail_retry.py` — retry a throttled notice.
- `backend/src/app/mail_kit_load.py` — import the kit, then drop the path.
- `backend/src/app/services/email.py` — build MIME inside the handler, log stripped subject marks, re-raise a retryable SES error when asked.
- Booking renderer and its comparison test. The renderer allowlist entry drops to the new length.

## Invariants this change preserves

- The kit files stay byte-for-byte.
- A customer send still does not raise, except a guide send that asks to re-raise a retryable SES error.
- `email_sent_at` is still set only after SES accepts the invoice.
- Logs still carry no address.

## Done when

- `pytest` on the mail, invoice, booking, recap, and assignment tests.
- `npm run test:infra` in `backend/infrastructure`.
- `ruff format` with the repository's ruff 0.3.0 on the touched Python files.

## Rollback

Revert the commits. Sign-in returns to the previous sender behaviour only if the whole mail branch is reverted with them.

## Open questions

None. The owner asked for every review finding, including the red-zone ones.
