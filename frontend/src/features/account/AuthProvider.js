'use client';

/**
 * Who is signed in, for every screen.
 *
 * The stored session is trusted at once and then confirmed with the server in
 * the background. Only an explicit "not signed in" (401) clears it: a network
 * failure keeps it, because being offline is not the same as being signed out.
 */

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { apiJson } from '@/lib/http';
import * as accountApi from './account-api';
import { clearSession, readSession, saveSession } from './session';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [session, setSession] = useState(null);
  // Whether the sign-in dialog is open. Lives here so any screen can open it
  // (the assistant, the save-place button) while UserMenu renders it.
  const [signInOpen, setSignInOpen] = useState(false);
  const token = session?.token || null;

  /** Take on a session ({ token, user }), or none when signed out. */
  const adopt = useCallback((answer) => {
    const next = answer && { token: answer.token, user: answer.user };
    if (next) saveSession(next);
    else clearSession();
    setSession(next);
  }, []);

  useEffect(() => {
    const stored = readSession();
    if (!stored) return;
    // Reading localStorage on mount is the external-system sync this rule allows.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setSession(stored);
    accountApi
      .fetchSession(stored.token)
      .then(({ user }) => adopt({ token: stored.token, user }))
      .catch((error) => {
        if (error.status === 401) adopt(null);
      });
  }, [adopt]);

  const value = useMemo(
    () => ({
      user: session?.user || null,
      token,
      signInOpen,
      openSignIn: () => setSignInOpen(true),
      closeSignIn: () => setSignInOpen(false),

      login: async (email, password) => adopt(await accountApi.login(email, password)),
      register: async (details) => adopt(await accountApi.register(details)),
      resetPassword: async (resetToken, newPassword) =>
        adopt(await accountApi.resetPassword(resetToken, newPassword)),
      requestPasswordReset: accountApi.requestPasswordReset,

      logout: async () => {
        adopt(null);
        // Signed out here either way; the server's copy expires by itself.
        await accountApi.logout(token).catch(() => {});
      },
      updateProfile: async (changes) => {
        const user = await accountApi.updateProfile(token, changes);
        adopt({ token, user: { ...session.user, ...user } });
      },
      changePassword: (currentPassword, newPassword) =>
        accountApi.changePassword(token, currentPassword, newPassword),
      deleteAccount: async (password) => {
        await accountApi.deleteAccount(token, password);
        adopt(null);
      },
    }),
    [session, token, signInOpen, adopt]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth must be inside AuthProvider');
  return context;
}

/** Calls the API as the signed-in person, or as a guest when signed out. */
export function useApi() {
  const { token } = useAuth();
  return useCallback((path, options) => apiJson(path, { ...options, token }), [token]);
}
