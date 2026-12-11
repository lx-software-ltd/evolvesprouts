# Plan: Admin sidebar sticks and ends at the collapse control

**Status**: Implemented
**Zone**: yellow

## Goal

On large screens the admin navigation card stays under the header while the main column scrolls, and its border ends at the collapse control. The card no longer stretches to the height of the panel beside it.

## Non-goals

Moving the navigation up beside the header. Changing the mobile menu, section order, or how collapse is stored.

## Files

- `apps/admin_web/src/components/app-shell.tsx`
- `apps/admin_web/src/app/globals.css`
- `apps/admin_web/tests/components/app-shell.test.tsx`

## Invariants this change preserves

Navigation order, the sticky page header, collapse persistence, and the mobile menu stay as they are. The collapsed rail still shows only the expand control.

## Done when

`npx vitest run tests/components/app-shell.test.tsx` passes in `apps/admin_web`. In the browser, a tall page keeps the navigation card under the header, the white card ends at the collapse control, the collapsed rail does the same, and the mobile menu still opens in normal document flow.

## Rollback

Revert the commit. The navigation card stretches with the main column again and scrolls away with the page.

## Open questions

None.
