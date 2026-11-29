'use client';

/**
 * Sign-in, against Tayari's own API (backend/app/routers/auth.py).
 *
 * The session token and the account it belongs to are kept in localStorage, so
 * the app knows who you are the moment it opens — including offline, which is
 * when a remembered list of places matters most. The token is then confirmed
 * with the server in the background; only an explicit "not signed in" (401)
 * clears it. A network failure keeps it, because being offline is not the same
 * as being signed out.
 */

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { apiFetch } from '@/lib/http';

const STORAGE_KEY = 'tayari.session';
const AuthContext = createContext(null);

function readStored() {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    const parsed = raw ? JSON.parse(raw) : null;
    return parsed?.token && parsed?.user ? parsed : null;
  } catch {
    return null;
  }
}

function writeStored(value) {
  try {
    if (value) window.localStorage.setItem(STORAGE_KEY, JSON.stringify(value));
    else window.localStorage.removeItem(STORAGE_KEY);
  } catch {
    /* private mode or full storage: the session lasts for this tab only */
  }
}

/** The stored token, for code outside React (e.g. lib functions). */
export function currentToken() {
  if (typeof window === 'undefined') return null;
  return readStored()?.token || null;
}

async function call(path, { method = 'GET', body, token } = {}) {
  const headers = {};
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (token) headers.Authorization = `Bearer ${token}`;
  const res = await apiFetch(path, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = res.status === 204 ? null : await res.json().catch(() => null);
  if (!res.ok) {
    const detail = Array.isArray(data?.detail)
      ? 'Check the details you entered.'
      : data?.detail || data?.error || `Request failed (${res.status})`;
    const error = new Error(detail);
    error.status = res.status;
    throw error;
  }
  return data;
}

export function AuthProvider({ children }) {
  const [session, setSession] = useState(null);
  const [loading, setLoading] = useState(true);
  // Whether the sign-in dialog is open. Lives here so any screen can open it
  // (the assistant, the save-place button) while UserMenu renders it.
  const [signInOpen, setSignInOpen] = useState(false);
  const openSignIn = useCallback(() => setSignInOpen(true), []);
  const closeSignIn = useCallback(() => setSignInOpen(false), []);

  const adopt = useCallback((value) => {
    writeStored(value);
    if (!value) {
      // Signed out: nothing of the account stays on a shared phone.
      try {
        window.localStorage.removeItem('tayari.places.account');
        window.localStorage.removeItem('tayari.assistant.account');
      } catch {
        /* storage blocked */
      }
    }
    setSession(value);
  }, []);

  useEffect(() => {
    const stored = readStored();
    // Reading localStorage on mount is the external-system sync this rule allows.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setSession(stored);
    setLoading(false);
    if (!stored) return;
    call('/api/auth/session', { token: stored.token })
      .then(({ user }) => adopt({ token: stored.token, user }))
      .catch((e) => {
        if (e.status === 401) adopt(null);
      });
  }, [adopt]);

  const login = useCallback(
    async (email, password) => {
      const data = await call('/api/auth/login', { method: 'POST', body: { email, password } });
      adopt({ token: data.token, user: data.user });
      return data.user;
    },
    [adopt]
  );

  const register = useCallback(
    async ({ email, password, displayName, role, language }) => {
      const data = await call('/api/auth/register', {
        method: 'POST',
        body: {
          email,
          password,
          display_name: displayName || undefined,
          preferred_role: role || undefined,
          preferred_language: language || undefined,
        },
      });
      adopt({ token: data.token, user: data.user });
      return data.user;
    },
    [adopt]
  );

  const logout = useCallback(async () => {
    const token = session?.token;
    adopt(null);
    if (token) await call('/api/auth/logout', { method: 'POST', token }).catch(() => {});
  }, [adopt, session]);

  const updateProfile = useCallback(
    async (changes) => {
      const user = await call('/api/user/me', { method: 'PUT', body: changes, token: session?.token });
      adopt({ token: session.token, user: { ...session.user, ...user } });
      return user;
    },
    [adopt, session]
  );

  const changePassword = useCallback(
    (currentPassword, newPassword) =>
      call('/api/auth/password', {
        method: 'POST',
        body: { current_password: currentPassword, new_password: newPassword },
        token: session?.token,
      }),
    [session]
  );

  const deleteAccount = useCallback(
    async (password) => {
      await call('/api/auth/account', { method: 'DELETE', body: { password }, token: session?.token });
      adopt(null);
    },
    [adopt, session]
  );

  const requestPasswordReset = useCallback(
    (email) => call('/api/auth/forgot', { method: 'POST', body: { email } }),
    []
  );

  const resetPassword = useCallback(
    async (token, newPassword) => {
      const data = await call('/api/auth/reset', { method: 'POST', body: { token, new_password: newPassword } });
      adopt({ token: data.token, user: data.user });
      return data.user;
    },
    [adopt]
  );

  /** Call the API as the signed-in user (or as a guest when signed out). */
  const authed = useCallback(
    (path, options = {}) => call(path, { ...options, token: session?.token }),
    [session]
  );

  const value = useMemo(
    () => ({
      user: session?.user || null,
      token: session?.token || null,
      loading,
      login,
      register,
      logout,
      updateProfile,
      changePassword,
      deleteAccount,
      requestPasswordReset,
      resetPassword,
      authed,
      signInOpen,
      openSignIn,
      closeSignIn,
    }),
    [session, loading, login, register, logout, updateProfile, changePassword, deleteAccount, requestPasswordReset, resetPassword, authed, signInOpen, openSignIn, closeSignIn]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be inside AuthProvider');
  return ctx;
}
