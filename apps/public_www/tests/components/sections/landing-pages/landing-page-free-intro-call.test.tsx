import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { LandingPageFreeIntroCall } from '@/components/sections/landing-pages/landing-page-free-intro-call';
import enContent from '@/content/en.json';
import bookAFreeCall from '@/content/landing-pages/book-a-free-call.json';
import * as reservationsData from '@/lib/reservations-data';

vi.mock('@/lib/public-calendar-availability-api', () => ({
  CALENDAR_PUBLIC_CLIENT_FETCH_TIMEOUT_MS: 30000,
  fetchIntroCallSlots: vi.fn(),
}));

vi.mock('@/lib/analytics', () => ({
  trackAnalyticsEvent: vi.fn(),
  trackPublicFormOutcome: vi.fn(),
  trackEcommerceEvent: vi.fn(),
}));

vi.mock('@/lib/meta-pixel', () => ({
  trackMetaPixelEvent: vi.fn(),
}));

const { fetchIntroCallSlots } = await import('@/lib/public-calendar-availability-api');

vi.mock('@/components/shared/turnstile-captcha', () => ({
  TurnstileCaptcha: ({
    onTokenChange,
  }: {
    onTokenChange: (token: string | null) => void;
  }) => (
    <div data-testid='mock-turnstile-captcha'>
      <button
        data-testid='mock-turnstile-captcha-solve'
        type='button'
        onClick={() => {
          onTokenChange('mock-turnstile-token');
        }}
      >
        Solve CAPTCHA
      </button>
    </div>
  ),
}));

const submitReservationSpy = vi.spyOn(reservationsData, 'submitReservation');

afterEach(() => {
  vi.mocked(fetchIntroCallSlots).mockReset();
  submitReservationSpy.mockReset();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

describe('LandingPageFreeIntroCall', () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(new Date('2026-05-04T00:00:00Z'));
    vi.stubGlobal('requestAnimationFrame', (cb: FrameRequestCallback) => {
      cb(0);
      return 0;
    });
    vi.stubGlobal('cancelAnimationFrame', vi.fn());
    vi.stubEnv('NEXT_PUBLIC_API_BASE_URL', 'https://api.evolvesprouts.com/api');
    vi.stubEnv('NEXT_PUBLIC_WWW_CRM_API_KEY', 'test-www-crm-api-key');
    vi.stubEnv('NEXT_PUBLIC_WHATSAPP_URL', 'https://wa.me/85290000000');
    vi.stubEnv('NEXT_PUBLIC_TURNSTILE_SITE_KEY', 'test-turnstile-site-key');
    vi.mocked(fetchIntroCallSlots).mockResolvedValue({
      slots: [
        { startIso: '2026-05-05T01:00:00.000Z', endIso: '2026-05-05T01:15:00.000Z' },
      ],
      fetchFailed: false,
    });
    submitReservationSpy.mockResolvedValue(undefined);
  });

  it('submits intro-call reservation when slot and fields are valid', async () => {
    render(
      <LandingPageFreeIntroCall
        locale='en'
        pageTitle={bookAFreeCall.en.meta.title}
        introContent={bookAFreeCall.en.introCall}
        paymentModalContent={enContent.bookingModal.paymentModal}
        commonAccessibility={enContent.common.accessibility}
        captchaContent={enContent.common.captcha}
        whatsappHref='https://wa.me/85290000000'
      />,
    );

    await waitFor(() => {
      expect(screen.getByRole('button', { name: '09:00' })).toBeInTheDocument();
    });

    expect(screen.queryByTestId('mock-turnstile-captcha')).toBeNull();

    fireEvent.click(screen.getByRole('button', { name: '09:00' }));

    const selectedSlotCard = screen.getByTestId('intro-call-selected-slot-card');
    expect(within(selectedSlotCard).getByText(bookAFreeCall.en.introCall.selectedSlotSummaryHeading))
      .toBeInTheDocument();
    expect(selectedSlotCard).toHaveTextContent('05 May @ 09:00');

    fireEvent.change(screen.getByLabelText(/Your name/i), {
      target: { value: 'Test Parent' },
    });
    fireEvent.change(screen.getByLabelText(/Your email/i), {
      target: { value: 'parent@example.com' },
    });

    const form = screen.getByRole('form', { name: bookAFreeCall.en.introCall.bookingSectionTitle });
    const terms = within(form).getByRole('checkbox', { name: /Terms/i });
    fireEvent.click(terms);

    await waitFor(() => {
      expect(screen.getByTestId('mock-turnstile-captcha')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByTestId('mock-turnstile-captcha-solve'));

    fireEvent.click(
      screen.getByRole('button', { name: bookAFreeCall.en.introCall.submitLabel }),
    );

    await waitFor(() => {
      expect(submitReservationSpy).toHaveBeenCalled();
    });

    const firstCall = submitReservationSpy.mock.calls[0];
    expect(firstCall?.[1]?.payload).toMatchObject({
      bookingSystem: 'intro-call-booking',
      serviceKey: 'intro-call',
      attendeeName: 'Test Parent',
      attendeeEmail: 'parent@example.com',
      primarySessionStartIso: '2026-05-05T01:00:00.000Z',
      primarySessionEndIso: '2026-05-05T01:15:00.000Z',
      totalAmount: 0,
      paymentMethod: 'free',
    });
    expect(
      (firstCall?.[1]?.payload as { serviceInstanceSlug?: string }).serviceInstanceSlug,
    ).toBeUndefined();
    expect(firstCall?.[1]?.turnstileToken).toBe('mock-turnstile-token');

    expect(screen.getByRole('heading', { name: bookAFreeCall.en.introCall.thankYouTitle }))
      .toBeInTheDocument();
  });

  async function fillAndSubmit(phone: string) {
    render(
      <LandingPageFreeIntroCall
        locale='en'
        pageTitle={bookAFreeCall.en.meta.title}
        introContent={bookAFreeCall.en.introCall}
        paymentModalContent={enContent.bookingModal.paymentModal}
        commonAccessibility={enContent.common.accessibility}
        captchaContent={enContent.common.captcha}
        whatsappHref='https://wa.me/85290000000'
      />,
    );

    fireEvent.click(await screen.findByRole('button', { name: '09:00' }));
    fireEvent.change(screen.getByLabelText(/Your name/i), {
      target: { value: 'Test Parent' },
    });
    fireEvent.change(screen.getByLabelText(/Your email/i), {
      target: { value: 'parent@example.com' },
    });
    const phoneInput = screen.getByRole('textbox', {
      name: bookAFreeCall.en.introCall.phoneFieldLabel,
    });
    fireEvent.change(phoneInput, { target: { value: phone } });
    fireEvent.click(screen.getByRole('checkbox', { name: /Terms/i }));
    fireEvent.click(await screen.findByTestId('mock-turnstile-captcha-solve'));
    fireEvent.click(
      screen.getByRole('button', { name: bookAFreeCall.en.introCall.submitLabel }),
    );
    return phoneInput;
  }

  it.each([
    { typed: '', phone: '', country: undefined },
    { typed: '9123 4567', phone: '91234567', country: 'HK' },
    { typed: '+852 9123 4567', phone: '91234567', country: 'HK' },
    { typed: '９１２３４５６７', phone: '91234567', country: 'HK' },
    { typed: '+65 8123 4567', phone: '81234567', country: 'SG' },
    { typed: '+1 416 555 0123', phone: '4165550123', country: 'CA' },
  ])('books with phone "$typed" sent as "$phone" in $country', async ({
    typed,
    phone,
    country,
  }) => {
    await fillAndSubmit(typed);

    await waitFor(() => {
      expect(submitReservationSpy).toHaveBeenCalledTimes(1);
    });
    const payload = submitReservationSpy.mock.calls[0]?.[1]?.payload;
    expect(payload?.attendeePhone).toBe(phone);
    expect(payload?.attendeeCountry).toBe(country);
    expect(
      await screen.findByRole('heading', { name: bookAFreeCall.en.introCall.thankYouTitle }),
    ).toBeInTheDocument();
  });

  it.each(['4123 4567', 'call me', '65 8123 4567'])(
    'shows an error on the phone field and does not submit "%s"',
    async (typed) => {
      const phoneInput = await fillAndSubmit(typed);

      expect(phoneInput).toHaveAttribute('aria-invalid', 'true');
      expect(phoneInput).toHaveAccessibleDescription(
        enContent.bookingModal.paymentModal.phoneInvalidForCountry,
      );
      expect(submitReservationSpy).not.toHaveBeenCalled();
    },
  );

  it('disables submit while the reservation request is pending', async () => {
    let resolveSubmit: (() => void) | undefined;
    const pending = new Promise<void>((resolve) => {
      resolveSubmit = resolve;
    });
    submitReservationSpy.mockReturnValue(pending as unknown as Promise<void>);

    render(
      <LandingPageFreeIntroCall
        locale='en'
        pageTitle={bookAFreeCall.en.meta.title}
        introContent={bookAFreeCall.en.introCall}
        paymentModalContent={enContent.bookingModal.paymentModal}
        commonAccessibility={enContent.common.accessibility}
        captchaContent={enContent.common.captcha}
        whatsappHref='https://wa.me/85290000000'
      />,
    );

    await waitFor(() => {
      expect(screen.getByRole('button', { name: '09:00' })).toBeInTheDocument();
    });

    expect(screen.queryByTestId('mock-turnstile-captcha')).toBeNull();

    fireEvent.click(screen.getByRole('button', { name: '09:00' }));

    await waitFor(() => {
      expect(screen.getByTestId('mock-turnstile-captcha')).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText(/Your name/i), {
      target: { value: 'Test Parent' },
    });
    fireEvent.change(screen.getByLabelText(/Your email/i), {
      target: { value: 'parent@example.com' },
    });

    const form = screen.getByRole('form', { name: bookAFreeCall.en.introCall.bookingSectionTitle });
    const terms = within(form).getByRole('checkbox', { name: /Terms/i });
    fireEvent.click(terms);

    fireEvent.click(screen.getByTestId('mock-turnstile-captcha-solve'));

    const submitButton = screen.getByRole('button', { name: bookAFreeCall.en.introCall.submitLabel });
    fireEvent.click(submitButton);

    await waitFor(() => {
      expect(submitButton).toBeDisabled();
    });

    resolveSubmit?.();
    await waitFor(() => {
      expect(submitReservationSpy).toHaveBeenCalled();
    });
    expect(
      screen.getByRole('heading', { name: bookAFreeCall.en.introCall.thankYouTitle }),
    ).toBeInTheDocument();
  });
});
