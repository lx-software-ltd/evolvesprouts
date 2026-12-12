'use client';

import { clsx } from 'clsx';

import {
  ExpandNavigationButton,
  useShellNavCollapse,
  useShellNavLayoutEffect,
} from '@/components/shell-nav-collapse';

export interface AdminTabItem<T extends string = string> {
  key: T;
  label: string;
}

export interface AdminTabStripProps<T extends string> {
  items: readonly AdminTabItem<T>[];
  activeKey: T;
  onChange: (key: T) => void;
  'aria-label'?: string;
  /**
   * Page-level strips host the collapsed-navigation control. Nested strips
   * (a filter inside a card) leave that control on the page frame.
   */
  hostNavToggle?: boolean;
}

/**
 * In-area view switcher (button group, not ARIA tabs). The active control is
 * a white card with a uniform 1px `slate-300` border on all four sides; hover
 * previews the same white surface. On phones the controls fill the row two
 * per line so every view stays readable without horizontal scrolling.
 */
export function AdminTabStrip<T extends string>({
  items,
  activeKey,
  onChange,
  'aria-label': ariaLabel,
  hostNavToggle = true,
}: AdminTabStripProps<T>) {
  const nav = useShellNavCollapse();
  const showNavToggle = hostNavToggle && nav.collapsed;
  useShellNavLayoutEffect(() => {
    if (!showNavToggle) {
      return;
    }
    nav.claim();
    return () => {
      nav.release();
    };
  }, [showNavToggle, nav.claim, nav.release]);

  return (
    <div
      className='grid grid-cols-2 gap-1 rounded-lg bg-slate-100 p-1 sm:inline-flex sm:flex-wrap'
      role='group'
      aria-label={ariaLabel ?? 'Section views'}
    >
      {showNavToggle ? (
        <ExpandNavigationButton className='mr-3 hidden lg:inline-flex' />
      ) : null}
      {items.map((item) => {
        const isActive = activeKey === item.key;
        return (
          <button
            key={item.key}
            type='button'
            aria-pressed={isActive}
            onClick={() => onChange(item.key)}
            className={clsx(
              'inline-flex h-9 w-full items-center justify-center rounded-md border px-3 text-sm font-semibold transition sm:w-auto',
              'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-slate-400',
              isActive
                ? 'border-slate-300 bg-white text-slate-900 shadow-sm'
                : 'border-transparent text-slate-600 hover:border-slate-300 hover:bg-white hover:text-slate-900'
            )}
          >
            {item.label}
          </button>
        );
      })}
    </div>
  );
}
