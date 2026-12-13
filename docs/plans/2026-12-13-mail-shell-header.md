# Plan: Customer mail header

**Status**: Done
**Zone**: yellow

## Goal

The orange bar on every customer transactional email is the title only. The line that says "Evolve Sprouts" above that title goes away. The picture above the bar is attached inside the message, so a mail client does not have to fetch a URL.

## Non-goals

- The sign-in message. It uses the kit layout, which has no picture and no orange title bar.
- The footer sign-off, which still says Evolve Sprouts.
- The artwork. The picture is the existing social image.
- CDK, billing, and invoice PDFs.

## Files

- `docs/plans/2026-12-13-mail-shell-header.md`
- `backend/src/app/templates/ses/email_shell.py`
- `backend/src/app/templates/ses/logo.png` — the same bytes as the public social image, so the Lambda bundle (which copies `backend/src`) can attach them
- `backend/src/app/services/email.py`
- `tests/test_mail_previews.py`
- `tests/test_services_email_mime_attachments.py`
- `tests/test_invoice_email_render.py`
- `tests/test_booking_confirmation_render.py`

## Invariants this change preserves

- Booking, intro call, contact, guide, and invoice mail still share `wrap_transactional_html`.
- The footer thank-you line still names Evolve Sprouts.
- Preview links stay on `example.com`.
- The FPS image still uses `cid:fps_qr`. `customer_billing.py` is not edited.
- `send_mime_email_with_optional_attachments` keeps its arguments.

## Done when

`pytest tests/test_mail_previews.py tests/test_services_email_mime_attachments.py tests/test_invoice_email_render.py tests/test_booking_confirmation_render.py tests/test_ses_contact_confirmation_templates.py tests/test_ses_invoice_email_templates.py tests/test_ses_media_download_templates.py tests/test_ses_booking_confirmation_templates.py` passes. `pre-commit run ruff-format --all-files` passes on the Python edits.

## Rollback

Revert this branch. Customer mail goes back to the remote picture URL and the brand line in the orange bar.

## Open questions

None.
