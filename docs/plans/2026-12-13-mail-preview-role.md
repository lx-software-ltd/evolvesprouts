# Plan: Evolve Sprouts mail preview role

**Status**: Done
**Zone**: red

The owner said on 13 Dec 2026: "What's left is Evolve Sprouts (registry, send-only role, then the same GitHub settings). Finding Alpha stays out. ... do both (evolve sprouts and optional)." That sentence is the approval for this role, for `deploy-backend.yml` and `cdk-diff.yml`, and for the pin move those files already took on the registry branch.

## Goal

A send-only role the `mail-preview` GitHub environment can assume. It may call `ses:SendEmail` and `ses:SendRawEmail` only when the From address is `SesSenderEmail` or `AuthEmailFromAddress` and every recipient is `MailPreviewTo`. An empty inbox matches no recipient.

## Non-goals

- Splitting the API stack. The test stack synthesizes to 388 resources with the role included. That is under the 495 guard and the CloudFormation cap of 500. The next change that would cross 495 still has to deal with the guard first.
- Creating the GitHub environment, the secret, or the variable from this agent. The token cannot. The owner creates the environment with a `main`-only branch rule before setting `MAIL_PREVIEW_ROLE_NAME`.
- Finding Alpha. A live Siu Tin Dei ticket send.

## Files

- `backend/infrastructure/lib/mail-preview-role.ts`
- `backend/infrastructure/lib/api-stack.ts`
- `backend/infrastructure/params/production.json`
- `backend/infrastructure/test/mail-preview-role.test.ts`
- `backend/infrastructure/package.json`
- `.github/workflows/deploy-backend.yml`
- `.github/workflows/cdk-diff.yml`
- `scripts/deploy/cdk-prepare.sh` (mask the inbox)
- `docs/architecture/setup.md`
- `docs/plans/2026-12-13-mail-preview-role.md`

## Invariants this change preserves

- `MailPreviewTo` is not in `pass-empty`. An empty secret is omitted, so a deploy does not clear a previously deployed inbox.
- The trust policy is `StringEquals` only: audience `sts.amazonaws.com` and the exact subject `repo:lx-software-ltd@321652495/evolvesprouts@1154094921:environment:mail-preview`.
- The grant is `Resource: *` because a display-name From is denied by an identity ARN.

## Done when

`npx ts-node --prefer-ts-exts test/mail-preview-role.test.ts` in `backend/infrastructure` passes. The printed resource count is at most 500.

## Rollback

Remove the role and the parameter, then deploy. Unset `MAIL_PREVIEW_ROLE_NAME` first so the workflow stops assuming it.

## Open questions

None.
