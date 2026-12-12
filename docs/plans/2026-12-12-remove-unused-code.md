# Plan: Remove confirmed unused code

**Status**: Done
**Zone**: yellow

## Goal

This change will remove symbols and files that nothing in the repository calls, and it will drop the placeholder public-site sections that were never mounted.

## Non-goals

- Do not change red-zone paths (migrations, billing, invoice PDFs, auth, authorizers, CDK, deploy workflows).
- Do not merge the Meta and WhatsApp webhook helpers, the copied ILIKE escape helpers, or the parallel admin panel editors.
- Do not delete the unmounted Connect section, the locale redirect route tree, or the deprecated legacy-import shims.
- Do not change API contracts, seed data, or database schema.

## Files

- `apps/public_www/src/components/sections/banner.tsx`
- `apps/public_www/src/components/sections/course-module.tsx`
- `apps/public_www/src/components/sections/free-resources.tsx`
- `apps/public_www/src/components/sections/real-stories.tsx`
- `apps/public_www/src/components/sections/why-joining-our-courses.tsx`
- `apps/public_www/src/components/sections/navbar/menu-items.tsx`
- `apps/public_www/src/lib/locale-document.ts`
- `apps/public_www/src/lib/analytics-taxonomy.ts`
- `apps/public_www/src/lib/booking-calendar-download.ts`
- `apps/public_www/src/lib/design-tokens.ts`
- `apps/public_www/src/content/en.json`
- `apps/public_www/src/content/zh-CN.json`
- `apps/public_www/src/content/zh-HK.json`
- `apps/public_www/tests/lib/locale-document.test.ts`
- `apps/admin_web/src/components/admin/shared/open-admin-asset-in-new-tab-button.tsx`
- `apps/admin_web/src/lib/phone-display.ts`
- `apps/admin_web/src/lib/contacts/contacts-panel-helpers.ts`
- `apps/admin_web/src/lib/public-site-page-urls.ts`
- `apps/admin_web/src/lib/referral-links.ts`
- `apps/admin_web/src/components/admin/services/consultation-form-fields.tsx`
- `apps/admin_web/tests/lib/phone-display.test.ts`
- `apps/admin_web/tests/lib/contacts-panel-helpers.test.ts`
- `apps/admin_web/tests/lib/public-site-page-urls.test.ts`
- `apps/admin_web/tests/lib/referral-links.test.ts`
- `backend/src/app/db/repositories/service_instance.py`
- `backend/src/app/db/repositories/location.py`
- `backend/src/app/db/repositories/note.py`
- `backend/src/app/db/repositories/enrollment.py`
- `backend/src/app/db/repositories/geographic_area.py`
- `scripts/python-file-length-allowlist.txt`
- `tests/test_public_events_repository.py`

## Invariants this change preserves

- Public routes, locale redirects, and the Connect copy pipeline stay as they are.
- `list_public_offerings` still filters to events when the caller passes `service_types={ServiceType.EVENT}`.
- Capacity counts still go through `get_enrollment_counts_for_instances`.
- Referral QR links still use `buildPublicReferralUrlWithSlug`.
- No OpenAPI, CDK, or seed change.

## Done when

- `pytest tests/test_public_events_repository.py` passes.
- `npx vitest run` covers the touched public and admin tests.
- `npm run validate:content` passes in `apps/public_www`.
- `pre-commit run ruff-format --all-files` passes before commit.
- `service_instance.py` is at or under 500 lines and leaves the file-length allowlist.

## Rollback

Revert the commit. No data migration is involved.

## Open questions

None. Each deletion was checked with a repository-wide search and had no production caller.
