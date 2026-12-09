# Plan: Partner key use mail

**Status**: Landed in this change
**Zone**: yellow for the token gate. The invoke permission is infrastructure, approved for this report.

## Goal

A request that presents a partner API token reports that use to the LX Software mailer. The mail is the existing `Partner key used` message. This repository does not send it.

## Non-goals

- Editing `backend/lambda/auth/**` or `backend/lambda/authorizers/**`.
- Sending the mail from this account.
- Reporting a request that has no token id.

## Files

- `backend/src/app/api/partner/key_notify.py`
- `backend/src/app/api/admin.py`
- `backend/src/app/api/partner/token_auth.py`
- `tests/api/test_partner_key_notify.py`
- `backend/infrastructure/lib/api-stack.ts`
- `docs/architecture/database-schema.md`

## Invariants this change preserves

- A partner request still succeeds or fails as it does today when the report cannot be delivered.
- The report names the key id. It does not contain the bearer token.
- An empty `PARTNER_KEY_NOTIFY_FUNCTION` reports nothing.
- Read-only tokens still cannot write.

## Done when

`python3 -m pytest tests/api/test_partner_key_notify.py -q` shows an allowed report, a write report, a denied report taken from the finished status (including a 404 and a billing denial), and no report when the function name is unset. The API stack test shows the admin function may invoke `lxsoftware-partner-key-notify` by name.

## Rollback

Revert the commit. This API stops reporting. The mailer stays.

## Open questions

The function name is `lxsoftware-partner-key-notify` in this stack's account and region. Until that function exists, the report fails open. The report fields are `keyId`, `label`, `scopes`, `reason`, `sourceIp`, `path`, `pathClass`, `method`, `kind`, `product`, `userAgent`, and `requestId`. A revoked or expired token is rejected by the authorizer before the handler, so it sends no mail. That follow-up is the LX Software plan `2026-12-09-partner-key-authorizer-denials`.
