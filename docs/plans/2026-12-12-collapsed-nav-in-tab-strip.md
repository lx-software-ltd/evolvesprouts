# Plan: Collapsed navigation opens from the tab row

**Status**: Implemented
**Zone**: yellow

## Goal

When the desktop navigation is collapsed, the main column uses the full width of the shell and the expand control sits in the page tab row at the same height as a tab. The control uses the active-tab surface (white, bordered) and keeps a gap before the first tab. Pages without a tab row still show that control in the same place.

## Non-goals

Changing the expanded navigation card, the mobile menu, section order, or how collapse is stored. Moving the control into tab strips that filter content inside a card.

## Files

- `apps/admin_web/src/components/app-shell.tsx`
- `apps/admin_web/src/components/shell-nav-collapse.tsx`
- `apps/admin_web/src/components/ui/admin-tab-strip.tsx`
- `apps/admin_web/src/components/admin/dashboard/cards/sale-plan-of-the-day-card.tsx`
- `apps/admin_web/tests/components/app-shell.test.tsx`
- `apps/admin_web/tests/components/ui/admin-layout-primitives.test.tsx`

## Invariants this change preserves

Navigation order, the sticky page header, collapse persistence, and the mobile menu stay as they are. The expanded navigation card still ends at the collapse control. The expand control stays desktop-only.

## Done when

`npx vitest run tests/components/app-shell.test.tsx tests/components/ui/admin-layout-primitives.test.tsx` passes in `apps/admin_web`. In the browser, collapsing the navigation removes the left rail, the main frame meets the shell's left padding, and the expand control is the first item in the tab row at tab height. A page with no tabs shows the same control above the frame.

## Rollback

Revert the commit. The collapsed desktop rail returns as a narrow column beside the main frame.

## Open questions

None.
