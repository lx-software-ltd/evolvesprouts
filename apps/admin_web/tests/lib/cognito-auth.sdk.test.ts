import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const AUTH_ENV = {
  NEXT_PUBLIC_COGNITO_DOMAIN: 'auth.example.com',
  NEXT_PUBLIC_COGNITO_CLIENT_ID: 'client-id',
  NEXT_PUBLIC_COGNITO_USER_POOL_ID: 'us-east-1_example',
  NEXT_PUBLIC_API_BASE_URL: 'https://api.example.com',
} as const;

function encodeJwt(payload: Record<string, unknown>) {
  const encode = (value: unknown) =>
    Buffer.from(JSON.stringify(value)).toString('base64url');
  return `${encode({ alg: 'RS256', kid: 'k' })}.${encode(payload)}.c2ln`;
}

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'content-type': 'application/x-amz-json-1.1' },
  });
}

describe('cognito-auth with the real SDK', () => {
  const calls: Array<{ target: string; body: Record<string, unknown> }> = [];

  beforeEach(() => {
    calls.length = 0;
    Object.entries(AUTH_ENV).forEach(([key, value]) => {
      process.env[key] = value;
    });
    vi.resetModules();

    const now = Math.floor(Date.now() / 1000);
    const token = (use: string) =>
      encodeJwt({
        sub: 'uuid-1',
        username: 'uuid-1',
        'cognito:username': 'uuid-1',
        token_use: use,
        exp: now + 3600,
        iat: now,
        iss: 'https://cognito-idp.us-east-1.amazonaws.com/us-east-1_example',
        client_id: 'client-id',
        aud: 'client-id',
      });

    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const request = input instanceof Request ? input : null;
        const headers = new Headers(init?.headers ?? request?.headers);
        const target = headers.get('x-amz-target') ?? '';
        const rawBody =
          typeof init?.body === 'string'
            ? init.body
            : request
              ? await request.text()
              : '{}';
        const body = JSON.parse(rawBody) as Record<string, unknown>;
        calls.push({ target, body });

        if (target.endsWith('InitiateAuth')) {
          return jsonResponse({
            ChallengeName: 'CUSTOM_CHALLENGE',
            Session: 'session-1-padding-padding',
            ChallengeParameters: { USERNAME: 'uuid-1' },
          });
        }

        if (target.endsWith('RespondToAuthChallenge')) {
          const responses = body.ChallengeResponses as
            | { ANSWER?: string }
            | undefined;
          if (responses?.ANSWER === '000000') {
            return jsonResponse({
              ChallengeName: 'CUSTOM_CHALLENGE',
              Session: 'session-2-padding-padding',
              ChallengeParameters: { USERNAME: 'uuid-1' },
            });
          }
          return jsonResponse({
            AuthenticationResult: {
              AccessToken: token('access'),
              IdToken: token('id'),
              RefreshToken: 'refresh-xyz',
              ExpiresIn: 3600,
              TokenType: 'Bearer',
            },
            ChallengeParameters: {},
          });
        }

        return jsonResponse({ __type: 'Unexpected', message: target }, 400);
      }),
    );
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('retries a wrong code and stores the refresh token under the Cognito username', async () => {
    const { initiatePasswordlessSignIn, respondToPasswordlessChallenge } =
      await import('@/lib/cognito-auth');

    const session = await initiatePasswordlessSignIn('Admin@Example.COM');
    expect(session.username).toBe('admin@example.com');
    expect(calls[0]?.body.AuthFlow).toBe('CUSTOM_AUTH');

    await expect(
      respondToPasswordlessChallenge(session, '000000'),
    ).rejects.toThrow('Invalid code. Please try again.');

    const tokens = await respondToPasswordlessChallenge(session, '123456');
    expect(tokens.refreshToken).toBe('refresh-xyz');
    expect(tokens.accessToken.split('.')).toHaveLength(3);
    expect(tokens.idToken.split('.')).toHaveLength(3);
    expect(session.storage.get('CognitoIdentityServiceProvider.client-id.LastAuthUser')).toBe(
      'uuid-1',
    );
  });
});
