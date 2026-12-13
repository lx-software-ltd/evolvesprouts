# Plan: Evolve Sprouts mail preview role

**Status**: Done
**Zone**: red

On 13 Dec 2026 the instruction was to do both Evolve Sprouts and the optional live ticket send. Finding Alpha stays out. The list that came with that instruction was the registry, the send-only role, then the same GitHub settings. "Optional" is the live Siu Tin Dei ticket send. This pull request does not send it: this VM cannot call the production admin Lambda. That instruction is the approval for this role, for `deploy-backend.yml` and `cdk-diff.yml`, and for the pin move those files already took on the registry branch.

## Goal

A send-only role the `mail-preview` GitHub environment can assume. It may call `ses:SendEmail` and `ses:SendRawEmail` only when the From address is `AuthEmailFromAddress` (`hello@evolvesprouts.com`) and every recipient is `MailPreviewTo`. An empty inbox matches no recipient. Set `CDK_PARAM_MAIL_PREVIEW_TO` before the Deploy Backend run that creates the role.

## Non-goals

- Splitting the API stack. The test stack synthesizes to 388 resources with the role included. That is under the 495 guard and the CloudFormation cap of 500. The next change that would cross 495 still has to deal with the guard first.
- Creating the GitHub environment, the secret, or the variable from this agent. The token cannot. The owner creates the environment with a `main`-only branch rule, sets `CDK_PARAM_MAIL_PREVIEW_TO`, deploys, then sets `MAIL_PREVIEW_ROLE_NAME`.
- Finding Alpha.
- The optional live Siu Tin Dei ticket send.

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
- The From condition is `AuthEmailFromAddress` only. Customer previews use `hello@evolvesprouts.com`.

## Done when

`npx ts-node --prefer-ts-exts test/mail-preview-role.test.ts` in `backend/infrastructure` passes. The printed resource count is at most 500.

## Rollback

Remove the role and the parameter, then deploy. Unset `MAIL_PREVIEW_ROLE_NAME` first so the workflow stops assuming it.

## Open questions

None.
