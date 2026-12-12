# Plan: SES template manager survives throttling

**Status**: Ready
**Zone**: yellow

## Goal

A production deploy that changes `backend/src/app/templates/ses/` no longer fails the `SesEmailTemplates` custom resource on `ThrottlingException`. The deploy of `6cec634` failed that way three times. Its rollback hit the same throttle and left the root and messaging stacks in `UPDATE_ROLLBACK_FAILED`.

## Non-goals

- Template wording.
- The deploy workflow's retry count.
- CDK changes. The function keeps its 60 second timeout.

## Files

- `backend/lambda/ses_template_manager/handler.py` — update first and create only when the template is missing, space the calls about one second apart, retry throttled calls with backoff, and fail before the Lambda timeout so CloudFormation gets an answer.
- `tests/test_lambda_remaining_handlers.py` — the upsert, throttle, failure, and deadline cases.
- `docs/architecture/lambdas.md` — the call pattern.

## Invariants this change preserves

- Every bundled template is created or updated on Create and Update.
- Delete keeps the templates.
- Any non-throttle SES error still fails the resource.
- CloudFormation always receives a response.

## Done when

- `pytest tests/test_lambda_remaining_handlers.py`.
- `pre-commit run ruff`, `ruff-format`, and `check-file-length` on the touched files.

## Rollback

Revert the commit. The handler goes back to create-then-update with no pacing.

## Open questions

None.
