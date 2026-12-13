# Plan: Evolve Sprouts customer mail preview

**Status**: Done
**Zone**: yellow

On 13 Dec 2026 the instruction was to do both Evolve Sprouts and the optional live ticket send. Finding Alpha stays out. The list that came with that instruction was the registry, the send-only role, then the same GitHub settings. "Optional" is the live Siu Tin Dei ticket send. This pull request does not send it: this VM cannot call the production admin Lambda. That instruction is the approval for this registry and for the red pin move in `deploy-*.yml` and `verify-rulesets.yml`. The role has its own plan.

## Goal

Write one fictional preview for each customer catalogue id, in each locale the send path already uses, plus one long booking variant. Invoice mail is English only, because `send_invoice_email` always uses `DEFAULT_INVOICE_EMAIL_LOCALE`. The shell footer comes from `merge_transactional_shell_template_data`, with links rewritten to `example.com`. The export writes the MIME the send path would hand to SES in staging. The mail-preview workflow renders those files and does not send on a pull request.

## Non-goals

- Finding Alpha.
- Internal catalogue ids (`es.contact.inquiry`, `es.website.recap`, `es.sales.lead-assigned`).
- Editing `customer_billing.py` or `customer_invoice_pdf.py`. The invoice preview calls `render_invoice_email` and attaches a placeholder PDF.
- The send-only role, the `MailPreviewTo` parameter, and the GitHub environment. Those are the next change.
- The optional live Siu Tin Dei ticket send.

## Files

- `docs/plans/2026-12-13-mail-preview-registry.md`
- `backend/src/app/services/email.py` — `build_customer_mime` returns the bytes; the send function still calls SES
- `backend/src/app/auth/passwordless.py` — one builder the send and the preview both call
- `backend/src/app/mail_previews.py`
- `backend/src/app/mail_kit/preview.py` and `backend/src/app/mail_kit.sha256`
- `scripts/mail/export_previews.py`
- `scripts/mail/customer-ids.txt`
- `tests/test_mail_previews.py`
- `tests/test_mail_kit_checksum.py`
- `.github/workflows/mail-preview.yml`
- Every workflow pin and `.pre-commit-config.yaml` move to `9d9c8edff267f7386e01f311b9f6fb4fa987a708` (`# main 2026-12-12`), the actions commit that contains the mail-preview action. The conformance check allows one actions commit. `deploy-*.yml` and `verify-rulesets.yml` are red; the 13 Dec sentence above is the approval for that pin move.

## Invariants this change preserves

- `send_mime_email_with_optional_attachments` keeps its arguments. `customer_billing.py` is not edited.
- Staging still redirects to `STAGING_TEST_EMAIL_ADDRESS` or skips. That variable is not renamed.
- Preview recipients are `preview@example.com`. Subjects are prefixed `[staging]`. Fixture links are `https://example.com/...`.
- The invoice preview does not set `email_sent_at`.

## Done when

`pytest tests/test_mail_previews.py tests/test_mail_kit_checksum.py` passes. The mail-preview checker accepts the export. `python3` workflow conformance accepts `mail-preview.yml` with one actions pin.

## Rollback

Revert this branch. No stack change ships with it.

## Open questions

None. The role and the GitHub environment follow in the next change.
