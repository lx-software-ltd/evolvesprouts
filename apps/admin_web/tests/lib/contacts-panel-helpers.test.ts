import { describe, expect, it } from 'vitest';

import { instagramHandleForStorage } from '@/lib/contacts/contacts-panel-helpers';

describe('instagram handle display', () => {
  it('stores handles without a leading @', () => {
    expect(instagramHandleForStorage(' @Mei.C ')).toBe('mei.c');
    expect(instagramHandleForStorage('mei.c')).toBe('mei.c');
    expect(instagramHandleForStorage('@')).toBeNull();
    expect(instagramHandleForStorage('')).toBeNull();
  });
});
