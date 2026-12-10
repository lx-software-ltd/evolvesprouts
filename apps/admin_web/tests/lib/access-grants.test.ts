import { describe, expect, it } from 'vitest';

import { applyGrantToggle } from '@/lib/access-grants';

const base = {
  'contacts.view': { manager: false, instructor: false, user: false },
  'contacts.edit': { manager: false, instructor: false, user: false },
};

describe('applyGrantToggle', () => {
  it('ticks Manager when User is ticked and ticks view when edit is ticked', () => {
    const next = applyGrantToggle(base, 'contacts.edit', 'user', true);
    expect(next['contacts.edit'].user).toBe(true);
    expect(next['contacts.edit'].manager).toBe(true);
    expect(next['contacts.view'].user).toBe(true);
    expect(next['contacts.view'].manager).toBe(true);
  });

  it('clears Instructor and User when Manager is cleared', () => {
    const granted = {
      'contacts.view': { manager: true, instructor: true, user: true },
    };
    const next = applyGrantToggle(granted, 'contacts.view', 'manager', false);
    expect(next['contacts.view']).toEqual({ manager: false, instructor: false, user: false });
  });
});
