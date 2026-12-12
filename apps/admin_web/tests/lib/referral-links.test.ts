import { describe, expect, it } from 'vitest';

import { buildPublicReferralUrlWithSlug } from '@/lib/referral-links';

describe('buildPublicReferralUrlWithSlug', () => {
  it('builds service path when service key is set', () => {
    expect(
      buildPublicReferralUrlWithSlug({
        baseUrl: 'https://www.example.com',
        locale: 'en',
        serviceKey: 'my-best-auntie-training-course',
        code: 'SAVE10',
        paramName: 'ref',
      }),
    ).toBe('https://www.example.com/en/services/my-best-auntie-training-course?ref=SAVE10');
  });

  it('builds locale home when service key is null', () => {
    expect(
      buildPublicReferralUrlWithSlug({
        baseUrl: 'https://www.example.com',
        locale: 'en',
        serviceKey: null,
        code: 'SAVE10',
        paramName: 'ref',
      }),
    ).toBe('https://www.example.com/en/?ref=SAVE10');
  });
});
