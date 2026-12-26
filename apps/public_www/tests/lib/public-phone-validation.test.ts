import { describe, expect, it } from 'vitest';

import { resolvePhoneInput } from '@/lib/public-phone-validation';

const valid = (region: string, nationalNumber: string) => ({
  status: 'valid',
  region,
  nationalNumber,
});

describe('resolvePhoneInput', () => {
  it.each([
    { label: 'empty', typed: '' },
    { label: 'spaces', typed: '   ' },
    { label: 'full-width space', typed: '\u3000' },
  ])('treats $label as blank', ({ typed }) => {
    expect(resolvePhoneInput(typed, 'HK')).toEqual({ status: 'blank' });
  });

  it.each([
    { typed: '91234567', selected: 'HK', expected: valid('HK', '91234567') },
    { typed: '9123-4567', selected: 'HK', expected: valid('HK', '91234567') },
    { typed: '852 9123 4567', selected: 'HK', expected: valid('HK', '91234567') },
    { typed: '8123 4567', selected: 'SG', expected: valid('SG', '81234567') },
    { typed: '06 1234 5678', selected: 'IT', expected: valid('IT', '0612345678') },
    { typed: '(416) 555-0123', selected: 'US', expected: valid('CA', '4165550123') },
    { typed: '(212) 555-0123', selected: 'US', expected: valid('US', '2125550123') },
  ])('reads "$typed" with $selected selected', ({ typed, selected, expected }) => {
    expect(resolvePhoneInput(typed, selected)).toEqual(expected);
  });

  it.each([
    { typed: '+852 9123 4567', selected: 'US', expected: valid('HK', '91234567') },
    { typed: '+65 8123 4567', selected: 'HK', expected: valid('SG', '81234567') },
    { typed: '+44 (0)20 7946 0123', selected: 'HK', expected: valid('GB', '2079460123') },
    { typed: '(+1) 416 555 0123', selected: 'HK', expected: valid('CA', '4165550123') },
  ])('uses the country of "$typed" over the selected $selected', ({
    typed,
    selected,
    expected,
  }) => {
    expect(resolvePhoneInput(typed, selected)).toEqual(expected);
  });

  it('reads full-width digits and plus signs', () => {
    expect(resolvePhoneInput('９１２３　４５６７', 'HK')).toEqual(valid('HK', '91234567'));
    expect(resolvePhoneInput('＋６５ ８１２３ ４５６７', 'HK')).toEqual(valid('SG', '81234567'));
  });

  it.each([
    { label: 'text without digits', typed: 'call me', selected: 'HK' },
    { label: 'a lone plus sign', typed: '+', selected: 'HK' },
    { label: 'a number that is too short', typed: '12', selected: 'HK' },
    { label: 'a number the API refuses', typed: '4123 4567', selected: 'HK' },
    { label: 'a foreign number without a plus sign', typed: '65 8123 4567', selected: 'HK' },
    { label: 'an ambiguous international prefix', typed: '0044 7911 123456', selected: 'HK' },
    { label: 'an extension', typed: '+852 9123 4567 ext 12', selected: 'HK' },
    { label: 'two numbers', typed: '9123 4567 / +65 8123 4567', selected: 'HK' },
    { label: 'a number with no country', typed: '+800 1234 5678', selected: 'HK' },
  ])('refuses $label', ({ typed, selected }) => {
    expect(resolvePhoneInput(typed, selected)).toEqual({ status: 'invalid' });
  });
});
