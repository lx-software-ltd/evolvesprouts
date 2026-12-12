# Plan: Share the Meta hub signature check

**Status**: Done
**Zone**: yellow

## Goal

This change will move the identical Meta and WhatsApp `X-Hub-Signature-256` check, and the raw-body decode it signs, into one helper. Each webhook will keep its own verify handshake, audit user, log lines, and ingest service.

## Non-goals

- Do not merge the subscription handshake. The reject log names the channel.
- Do not change the header name, the `sha256=` prefix, the digest, or the length check before `compare_digest`.
- Do not change routes, OpenAPI, CDK, or seed data.

## Files

- `backend/src/app/api/meta_hub_signature.py`
- `backend/src/app/api/public_meta_webhook.py`
- `backend/src/app/api/public_whatsapp_webhook.py`
- `tests/test_meta_hub_signature.py`

## Invariants this change preserves

- The signature is HMAC-SHA256 of the decoded raw body, hex, prefixed with `sha256=`.
- Header lookup stays case-insensitive and uses the first matching header.
- A digest of the wrong length returns false before `compare_digest`.
- Base64 bodies are decoded before signing. Invalid base64 becomes empty bytes.
- Meta audit user stays `webhook:meta`. WhatsApp audit user stays `webhook:whatsapp`.

## Done when

- `pytest tests/test_meta_hub_signature.py tests/test_public_meta_webhook_api.py tests/test_public_whatsapp_webhook_api.py` passes.
- `pre-commit run ruff-format --all-files` passes.

## Rollback

Revert the commit. No data migration is involved.

## Open questions

None. The two function bodies match.
