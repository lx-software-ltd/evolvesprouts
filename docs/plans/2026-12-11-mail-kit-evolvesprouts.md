# Plan: Mail kit phase 5 (Evolve Sprouts)

**Status**: Ready
**Zone**: yellow. `customer_billing.py` is red. This plan edits it only to name the catalogue id, to record a send only when SES accepts it, and to remove the receipt mail that has no caller.

## Goal

Send Evolve Sprouts mail through the copied mail kit. Internal notices and the sign-in link are kit messages. Customer mail keeps its stored template wording and shell. The shell shows the brand name as text. Subjects follow the catalogue. Calendar files and the FPS image stay attached.

## Non-goals

- CDK, IAM, and deploy workflows.
- Invoice PDF rendering (`customer_invoice_pdf.py`).
- Rewriting booking, invoice, contact, or guide copy into new sentences.
- Mailchimp.

## Files

- `backend/src/app/mail_kit/` — copy of the lx-software kit, pinned by `mail_kit.sha256`.
- `backend/src/app/services/mail_outbound.py` — SES v1 adapter and `deliver`.
- `backend/src/app/services/email.py` — customer MIME keeps inline images and calendar attachments, and adds the kit headers.
- Notice, sign-in, contact, booking, guide, and invoice callers.
- `backend/src/app/templates/ses/email_shell.py` — brand name as text in the header.
- `backend/src/app/services/customer_billing.py` — catalogue id, success-only `email_sent_at`, receipt mail removed.

## Invariants this change preserves

- `deliver` and the customer MIME send do not raise.
- SES receives the bare From address. The display name is only in the MIME From header.
- One log line: catalogue id, SES id, recipient count. Never an address.
- Outside production (`DEPLOYMENT_STAGE` is not `production`) the subject starts with `[staging]`. Customer mail goes to `STAGING_TEST_EMAIL_ADDRESS` or is skipped. Internal mail keeps its recipients.
- A required sales recap still raises when it cannot be sent. An optional one does not.
- Stored SES template modules stay. Live sends render those templates and send raw MIME.

## Done when

- `pytest tests/test_mail_kit_evolvesprouts.py tests/test_mail_kit_checksum.py tests/test_send_invoice_email.py tests/test_services_email_mime_attachments.py tests/test_booking_confirmation_fps_qr.py tests/test_public_form_internal_notifications.py tests/test_sales_assignment.py tests/test_invoice_email_render.py`
- `ruff check` on the touched modules.
- `sha256sum -c` against `backend/src/app/mail_kit.sha256`.

## Rollback

Revert the commits. Mail returns to the previous senders. The copied kit can stay.

## Open questions

None. The owner asked for Evolve Sprouts after the other three products merged.
