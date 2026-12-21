import {
  CognitoAuth,
  UsernameExistsException,
  type StorageAdapter,
} from 'amazon-cognito-identity-js';

import { appConfig } from './config';

export interface PasswordlessTokens {
  accessToken: string;
  idToken: string;
  refreshToken?: string;
  expiresAt: number;
}

export interface PasswordlessSession {
  username: string;
  auth: CognitoAuth;
  storage: Map<string, string>;
}

function createMemoryStorage(): {
  storage: Map<string, string>;
  adapter: StorageAdapter;
} {
  const storage = new Map<string, string>();
  return {
    storage,
    adapter: {
      getItem: async (key) => storage.get(key) ?? null,
      setItem: async (key, value) => {
        storage.set(key, value);
      },
      removeItem: async (key) => {
        storage.delete(key);
      },
    },
  };
}

function getClientConfig() {
  const userPoolId = appConfig.cognitoUserPoolId.trim();
  const clientId = appConfig.cognitoClientId.trim();

  if (!userPoolId || !clientId) {
    throw new Error('Cognito User Pool ID or Client ID is not configured.');
  }

  return { userPoolId, clientId };
}

function createAuth(adapter: StorageAdapter): CognitoAuth {
  const { userPoolId, clientId } = getClientConfig();
  return new CognitoAuth({
    userPoolId,
    clientId,
    tokenStorage: adapter,
  });
}

function readRefreshToken(
  storage: Map<string, string>,
  clientId: string,
  username: string,
): string | undefined {
  const lastAuthUser =
    storage.get(`CognitoIdentityServiceProvider.${clientId}.LastAuthUser`) ??
    username;
  return (
    storage.get(
      `CognitoIdentityServiceProvider.${clientId}.${lastAuthUser}.refreshToken`,
    ) ?? undefined
  );
}

export async function initiatePasswordlessSignIn(
  email: string,
): Promise<PasswordlessSession> {
  const username = email.toLowerCase().trim();
  const { adapter, storage } = createMemoryStorage();
  const auth = createAuth(adapter);
  const result = await auth.signIn({
    username,
    options: { authFlowType: 'CUSTOM_WITHOUT_SRP' },
  });

  if (result.isSignedIn) {
    throw new Error('Unexpected authentication success without challenge.');
  }
  if (result.nextStep.signInStep !== 'CONFIRM_SIGN_IN_WITH_CUSTOM_CHALLENGE') {
    throw new Error('Unexpected sign-in step.');
  }

  return { username, auth, storage };
}

export async function respondToPasswordlessChallenge(
  session: PasswordlessSession,
  code: string,
): Promise<PasswordlessTokens> {
  const result = await session.auth.confirmSignIn({
    challengeResponse: code.trim(),
  });
  if (!result.isSignedIn) {
    throw new Error('Invalid code. Please try again.');
  }

  const { tokens } = await session.auth.fetchAuthSession();
  if (!tokens?.accessToken || !tokens.idToken) {
    throw new Error('Cognito did not return a session.');
  }

  const expiresAt = Number(tokens.accessToken.payload.exp) * 1000;
  const { clientId } = getClientConfig();

  return {
    accessToken: tokens.accessToken.toString(),
    idToken: tokens.idToken.toString(),
    refreshToken: readRefreshToken(session.storage, clientId, session.username),
    expiresAt,
  };
}

export async function signUpPasswordlessUser(email: string): Promise<void> {
  const username = email.toLowerCase().trim();
  const { adapter } = createMemoryStorage();
  const auth = createAuth(adapter);

  try {
    await auth.signUp({
      username,
      password: generateSecurePassword(),
      options: { userAttributes: { email: username } },
    });
  } catch (error) {
    if (
      error instanceof UsernameExistsException ||
      (error instanceof Error && error.name === 'UsernameExistsException')
    ) {
      return;
    }
    throw error;
  }
}

function generateSecurePassword() {
  const chars = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789!@#$%^&*';
  const array = new Uint8Array(32);
  crypto.getRandomValues(array);
  return Array.from(array, (byte) => chars[byte % chars.length]).join('');
}
