# Plan: Keep Dependabot CI green

**Status**: Done
**Zone**: red

## Goal

This change will stop the recurring Dependabot CI failures. Public website
tests will keep a mobile-first `matchMedia` stub so jsdom 31.3 does not
treat the default viewport as desktop hover. The actions-pin test will
read the workflow SHA instead of a hardcoded commit, and Dependabot will
open one pull request that updates `lx-software-ltd/actions` pins together
with the matching `.pre-commit-config.yaml` rev. The CDK postinstall
script will rewrite the bundled minimatch lockfile entry only when that
entry is still unpatched. Admin passwordless sign-in will use
`amazon-cognito-identity-js` 10. Admin web and training will override
`semver` to 7.x so a stale security job does not keep seeing 6.3.2.

## Non-goals

No CDK stack, IAM, or deploy-workflow change. No change to the batch
workflow template. No Playwright. No rewrite of hosted UI login.

## Files

- `docs/plans/2026-12-22-dependabot-ci.md`
- `docs/plans/README.md`
- `docs/architecture/decisions.md`
- `.github/dependabot.yml`
- `tests/test_dependabot_batch_workflow.py`
- `apps/public_www/tests/setup.ts`
- `apps/public_www/package.json`
- `apps/public_www/package-lock.json`
- `apps/admin_web/src/lib/cognito-auth.ts`
- `apps/admin_web/src/components/auth-provider.tsx`
- `apps/admin_web/tests/lib/cognito-auth.test.ts`
- `apps/admin_web/package.json`
- `apps/admin_web/package-lock.json`
- `apps/training/package.json`
- `apps/training/package-lock.json`
- `backend/infrastructure/scripts/patch-bundled-aws-cdk-lib-deps.js`
- `backend/infrastructure/test/bundled-minimatch.test.mjs`

## Invariants this change preserves

Passwordless admin sign-in still uses the custom challenge, then stores
tokens through `storeTokensFromPasswordless`. Workflow conformance still
requires one actions commit and a matching pre-commit rev. The bundled
minimatch copy stays at 11.0.1 or newer. Production attestation stays
fail-closed.

## Done when

`npx vitest run tests/components/sections/service-card.test.tsx` passes in
`apps/public_www` on jsdom 31.3. `npx vitest run tests/lib/cognito-auth.test.ts`
passes in `apps/admin_web`. `python3 -m unittest tests/test_dependabot_batch_workflow.py -v`
passes. `npm run test:infra` passes in `backend/infrastructure`. Area lint
commands pass.

## Rollback

Revert the pull request.

## Open questions

None.
