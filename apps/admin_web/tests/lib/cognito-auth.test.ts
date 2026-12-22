import { beforeEach, describe, expect, it, vi } from 'vitest';

const AUTH_ENV = {
  NEXT_PUBLIC_COGNITO_DOMAIN: 'auth.example.com',
  NEXT_PUBLIC_COGNITO_CLIENT_ID: 'client-id',
  NEXT_PUBLIC_COGNITO_USER_POOL_ID: 'us-east-1_example',
  NEXT_PUBLIC_API_BASE_URL: 'https://api.example.com',
} as const;

const signIn = vi.fn();
const confirmSignIn = vi.fn();
const fetchAuthSession = vi.fn();
const signUp = vi.fn();
const storages: Array<{
  getItem: (key: string) => Promise<string | null>;
  setItem: (key: string, value: string) => Promise<void>;
  removeItem: (key: string) => Promise<void>;
}> = [];

vi.mock('amazon-cognito-identity-js', () => {
  class UsernameExistsException extends Error {
    name = 'UsernameExistsException';
  }

  class CognitoAuth {
    tokenStorage: (typeof storages)[number];

    constructor(config: { tokenStorage: (typeof storages)[number] }) {
      this.tokenStorage = config.tokenStorage;
      storages.push(config.tokenStorage);
    }

    signIn = signIn;
    confirmSignIn = confirmSignIn;
    fetchAuthSession = fetchAuthSession;
    signUp = signUp;
  }

  return { CognitoAuth, UsernameExistsException };
});

function setAuthEnv() {
  Object.entries(AUTH_ENV).forEach(([key, value]) => {
    process.env[key] = value;
  });
}

async function loadCognitoAuth() {
  setAuthEnv();
  vi.resetModules();
  return import('@/lib/cognito-auth');
}

describe('cognito-auth', () => {
  beforeEach(() => {
    storages.length = 0;
    signIn.mockReset();
    confirmSignIn.mockReset();
    fetchAuthSession.mockReset();
    signUp.mockReset();
  });

  it('starts a custom challenge and keeps the auth session', async () => {
    signIn.mockResolvedValue({
      isSignedIn: false,
      nextStep: { signInStep: 'CONFIRM_SIGN_IN_WITH_CUSTOM_CHALLENGE' },
    });

    const { initiatePasswordlessSignIn } = await loadCognitoAuth();
    const session = await initiatePasswordlessSignIn(' Admin@Example.COM ');

    expect(session.username).toBe('admin@example.com');
    expect(signIn).toHaveBeenCalledWith({
      username: 'admin@example.com',
      options: { authFlowType: 'CUSTOM_WITHOUT_SRP' },
    });
  });

  it('returns stored tokens after a valid custom challenge answer', async () => {
    signIn.mockResolvedValue({
      isSignedIn: false,
      nextStep: { signInStep: 'CONFIRM_SIGN_IN_WITH_CUSTOM_CHALLENGE' },
    });
    confirmSignIn.mockImplementation(async () => {
      const storage = storages[0];
      await storage.setItem(
        'CognitoIdentityServiceProvider.client-id.LastAuthUser',
        'admin@example.com',
      );
      await storage.setItem(
        'CognitoIdentityServiceProvider.client-id.admin@example.com.refreshToken',
        'refresh-token',
      );
      return { isSignedIn: true, nextStep: { signInStep: 'DONE' } };
    });
    fetchAuthSession.mockResolvedValue({
      tokens: {
        accessToken: {
          payload: { exp: 1_700_000_000 },
          toString: () => 'access-token',
        },
        idToken: {
          payload: {},
          toString: () => 'id-token',
        },
      },
    });

    const { initiatePasswordlessSignIn, respondToPasswordlessChallenge } =
      await loadCognitoAuth();
    const session = await initiatePasswordlessSignIn('admin@example.com');
    const tokens = await respondToPasswordlessChallenge(session, ' 123456 ');

    expect(confirmSignIn).toHaveBeenCalledWith({ challengeResponse: '123456' });
    expect(tokens).toEqual({
      accessToken: 'access-token',
      idToken: 'id-token',
      refreshToken: 'refresh-token',
      expiresAt: 1_700_000_000_000,
    });
  });

  it('treats an existing username as a successful sign-up', async () => {
    const { UsernameExistsException } = await import(
      'amazon-cognito-identity-js'
    );
    signUp.mockRejectedValue(new UsernameExistsException('exists'));

    const { signUpPasswordlessUser } = await loadCognitoAuth();
    await expect(
      signUpPasswordlessUser('Admin@Example.COM'),
    ).resolves.toBeUndefined();
    expect(signUp).toHaveBeenCalledWith({
      username: 'admin@example.com',
      password: expect.any(String),
      options: { userAttributes: { email: 'admin@example.com' } },
    });
  });
});
