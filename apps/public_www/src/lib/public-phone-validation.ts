// The `max` metadata applies the same number patterns as the API's `phonenumbers`
// package. The default metadata only checks length for most countries.
import {
  getCountryCallingCode,
  parsePhoneNumberFromString,
  type CountryCode,
} from 'libphonenumber-js/max';

export type PhoneInputResult =
  | { status: 'blank' }
  | { status: 'invalid' }
  | { status: 'valid'; region: string; nationalNumber: string };

const INVALID: PhoneInputResult = { status: 'invalid' };

/**
 * Resolves typed phone text to the region and national digits the API stores.
 *
 * A leading `+` makes the number international, so its own country wins over the
 * selected one. Without it the number must use the selected country's calling code.
 */
export function resolvePhoneInput(input: string, selectedRegion: string): PhoneInputResult {
  const text = input.normalize('NFKC').trim();
  if (!text) {
    return { status: 'blank' };
  }

  const plusIndex = text.lastIndexOf('+');
  const isInternational = plusIndex >= 0;
  if (isInternational && /\d/.test(text.slice(0, plusIndex))) {
    return INVALID;
  }

  const digits = text.replace(/\D/g, '');
  const region = selectedRegion as CountryCode;
  const parsed = parsePhoneNumberFromString(isInternational ? `+${digits}` : digits, region);
  if (!parsed?.country || !parsed.isValid()) {
    return INVALID;
  }
  if (!isInternational && parsed.countryCallingCode !== getCountryCallingCode(region)) {
    return INVALID;
  }

  return { status: 'valid', region: parsed.country, nationalNumber: parsed.nationalNumber };
}
