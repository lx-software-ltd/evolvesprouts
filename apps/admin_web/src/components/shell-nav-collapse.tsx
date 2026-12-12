'use client';

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react';
import clsx from 'clsx';

import ArrowRightIcon from './icons/svg/arrow-right-icon.svg';

type ShellNavCollapseValue = {
  collapsed: boolean;
  claimed: boolean;
  expand: () => void;
  claim: () => void;
  release: () => void;
};

const ShellNavCollapseContext = createContext<ShellNavCollapseValue | null>(null);

const NOOP = () => {};

const IDLE: ShellNavCollapseValue = {
  collapsed: false,
  claimed: false,
  expand: NOOP,
  claim: NOOP,
  release: NOOP,
};

/**
 * `useLayoutEffect` on the client so a page tab strip can claim the control
 * before paint. The server render never claims (collapse is read after mount).
 */
export const useShellNavLayoutEffect = typeof window === 'undefined' ? useEffect : useLayoutEffect;

export function useShellNavCollapse(): ShellNavCollapseValue {
  return useContext(ShellNavCollapseContext) ?? IDLE;
}

export function ShellNavCollapseProvider({
  collapsed,
  onExpand,
  children,
}: {
  collapsed: boolean;
  onExpand: () => void;
  children: ReactNode;
}) {
  const claimants = useRef(0);
  const [claimed, setClaimed] = useState(false);
  const claim = useCallback(() => {
    claimants.current += 1;
    setClaimed(true);
  }, []);
  const release = useCallback(() => {
    claimants.current = Math.max(0, claimants.current - 1);
    setClaimed(claimants.current > 0);
  }, []);
  const value = useMemo(
    () => ({ collapsed, claimed, expand: onExpand, claim, release }),
    [collapsed, claimed, onExpand, claim, release]
  );

  return (
    <ShellNavCollapseContext.Provider value={value}>{children}</ShellNavCollapseContext.Provider>
  );
}

/**
 * Same height as a tab (`h-9`). Display is supplied by the caller so the
 * control can stay out of the phone tab grid (`hidden lg:inline-flex`)
 * without fighting an unprefixed `inline-flex`.
 */
export function ExpandNavigationButton({ className = 'inline-flex' }: { className?: string }) {
  const { expand } = useShellNavCollapse();
  return (
    <button
      type='button'
      onClick={expand}
      aria-label='Expand navigation panel'
      className={clsx(
        'h-9 w-9 shrink-0 items-center justify-center rounded-md border border-slate-300 bg-white text-slate-900 shadow-sm transition',
        'hover:border-slate-300 hover:bg-white hover:text-slate-900',
        'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-slate-400',
        className
      )}
    >
      <ArrowRightIcon className='h-4 w-4' />
    </button>
  );
}

/** Tab-row chrome for pages that have no view switcher. */
export function CollapsedNavTabFallback() {
  const { collapsed, claimed } = useShellNavCollapse();
  if (!collapsed || claimed) {
    return null;
  }
  return (
    <div
      className='mb-4 hidden items-center gap-1 rounded-lg bg-slate-100 p-1 lg:inline-flex'
      data-testid='collapsed-nav-tab'
    >
      <ExpandNavigationButton />
    </div>
  );
}
