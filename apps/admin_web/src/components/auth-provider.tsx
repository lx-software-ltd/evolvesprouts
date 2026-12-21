'use client';

import type { ReactNode } from 'react';

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';

import {
  completeLogin,
  ensureFreshTokens,
  getUserProfile,
  hasStaffAdminAccess,
  startLogin,
  startLogout,
  storeTokensFromPasswordless,
  type LoginOptions,
} from '../lib/auth';
import {
  initiatePasswordlessSignIn,
  respondToPasswordlessChallenge,
  signUpPasswordlessUser,
  type PasswordlessSession,
} from '../lib/cognito-auth';
import { getConfigErrors } from '../lib/config';

export type AuthStatus =
  | 'loading'
  | 'authenticated'
  | 'authenticated_no_access'
  | 'unauthenticated';

export type PasswordlessStatus =
  | 'idle'
  | 'sending'
  | 'challenge'
  | 'verifying'
  | 'error';

export interface AuthContextValue {
  status: AuthStatus;
  user: ReturnType<typeof getUserProfile> | null;
  configErrors: string[];
  error: string;
  login: (options?: LoginOptions) => Promise<void>;
  logout: () => void;
  passwordlessStatus: PasswordlessStatus;
  passwordlessError: string;
  passwordlessEmail: string;
  sendPasswordlessCode: (email: string) => Promise<void>;
  verifyPasswordlessCode: (code: string) => Promise<void>;
  resetPasswordless: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<AuthStatus>('loading');
  const [user, setUser] = useState<AuthContextValue['user']>(null);
  const [error, setError] = useState('');
  const configErrors = useMemo(() => getConfigErrors(), []);

  const [passwordlessStatus, setPasswordlessStatus] =
    useState<PasswordlessStatus>('idle');
  const [passwordlessError, setPasswordlessError] = useState('');
  const [passwordlessEmail, setPasswordlessEmail] = useState('');
  const [passwordlessSession, setPasswordlessSession] =
    useState<PasswordlessSession | null>(null);

  useEffect(() => {
    let isMounted = true;

    const loadSession = async () => {
      if (configErrors.length > 0) {
        if (isMounted) {
          setStatus('unauthenticated');
        }
        return;
      }
      try {
        let tokens = await ensureFreshTokens();
        if (typeof window !== 'undefined') {
          const url = new URL(window.location.href);
          if (!tokens && url.searchParams.has('code')) {
            const redirectPath = await completeLogin();
            if (!isMounted) {
              return;
            }
            tokens = await ensureFreshTokens();
            if (!isMounted) {
              return;
            }
            if (redirectPath !== url.pathname) {
              window.location.replace(redirectPath);
              return;
            }
          }
        }
        if (!isMounted) {
          return;
        }
        if (tokens) {
          const profile = getUserProfile(tokens);
          setError('');
          setUser(profile);
          setStatus(
            hasStaffAdminAccess(profile.groups) ? 'authenticated' : 'authenticated_no_access'
          );
        } else {
          setStatus('unauthenticated');
        }
      } catch (sessionError) {
        if (!isMounted) {
          return;
        }
        const message =
          sessionError instanceof Error
            ? sessionError.message
            : 'Unable to load session.';
        setError(message);
        setStatus('unauthenticated');
      }
    };

    void loadSession();

    return () => {
      isMounted = false;
    };
  }, [configErrors]);

  const login = useCallback(async (options?: LoginOptions) => {
    await startLogin(options);
  }, []);

  const logout = useCallback(() => {
    startLogout();
  }, []);

  const sendPasswordlessCode = useCallback(async (email: string) => {
    const normalizedEmail = email.toLowerCase().trim();
    if (!normalizedEmail) {
      setPasswordlessError('Please enter your email address.');
      setPasswordlessStatus('error');
      return;
    }

    setPasswordlessEmail(normalizedEmail);
    setPasswordlessError('');
    setPasswordlessStatus('sending');

    try {
      await signUpPasswordlessUser(normalizedEmail);
      const nextSession = await initiatePasswordlessSignIn(normalizedEmail);
      setPasswordlessSession(nextSession);
      setPasswordlessStatus('challenge');
    } catch (sendError) {
      const message =
        sendError instanceof Error
          ? sendError.message
          : 'Failed to send verification code.';
      setPasswordlessError(message);
      setPasswordlessStatus('error');
    }
  }, []);

  const verifyPasswordlessCode = useCallback(
    async (code: string) => {
      if (!passwordlessSession) {
        setPasswordlessError('Session expired. Please request a new code.');
        setPasswordlessStatus('error');
        return;
      }

      const trimmedCode = code.trim();
      if (!trimmedCode) {
        setPasswordlessError('Please enter the verification code.');
        setPasswordlessStatus('error');
        return;
      }

      setPasswordlessError('');
      setPasswordlessStatus('verifying');

      try {
        const tokens = await respondToPasswordlessChallenge(
          passwordlessSession,
          trimmedCode,
        );
        await storeTokensFromPasswordless(tokens);
        const profile = getUserProfile({
          accessToken: tokens.accessToken,
          idToken: tokens.idToken,
          refreshToken: tokens.refreshToken,
          expiresAt: tokens.expiresAt,
        });

        setUser(profile);
        setStatus(
          hasStaffAdminAccess(profile.groups) ? 'authenticated' : 'authenticated_no_access'
        );
        setPasswordlessStatus('idle');
        setPasswordlessSession(null);
        setPasswordlessEmail('');
      } catch (verifyError) {
        const message =
          verifyError instanceof Error ? verifyError.message : 'Failed to verify code.';
        setPasswordlessError(message);
        setPasswordlessStatus('challenge');
      }
    },
    [passwordlessSession]
  );

  const resetPasswordless = useCallback(() => {
    setPasswordlessStatus('idle');
    setPasswordlessError('');
    setPasswordlessEmail('');
    setPasswordlessSession(null);
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      status,
      user,
      configErrors,
      error,
      login,
      logout,
      passwordlessStatus,
      passwordlessError,
      passwordlessEmail,
      sendPasswordlessCode,
      verifyPasswordlessCode,
      resetPasswordless,
    }),
    [
      status,
      user,
      configErrors,
      error,
      login,
      logout,
      passwordlessStatus,
      passwordlessError,
      passwordlessEmail,
      sendPasswordlessCode,
      verifyPasswordlessCode,
      resetPasswordless,
    ]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within AuthProvider.');
  }
  return context;
}
