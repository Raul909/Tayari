/** Accounts, in Tayari's own API (backend/app/routers/auth.py and user.py). */

import { apiJson } from '@/lib/http';

/** Which account features the server has switched on, such as reset emails. */
export const fetchCapabilities = () => apiJson('/api/auth/capabilities');

/** Confirms a stored token. Answers { user }, or fails with status 401. */
export const fetchSession = (token) => apiJson('/api/auth/session', { token });

/** Signing in, registering and resetting a password all answer { token, user }. */
export const login = (email, password) =>
  apiJson('/api/auth/login', { method: 'POST', body: { email, password } });

export const register = ({ email, password, displayName, role, language }) =>
  apiJson('/api/auth/register', {
    method: 'POST',
    body: {
      email,
      password,
      display_name: displayName || undefined,
      preferred_role: role,
      preferred_language: language,
    },
  });

export const resetPassword = (resetToken, newPassword) =>
  apiJson('/api/auth/reset', { method: 'POST', body: { token: resetToken, new_password: newPassword } });

export const requestPasswordReset = (email) => apiJson('/api/auth/forgot', { method: 'POST', body: { email } });

export const logout = (token) => apiJson('/api/auth/logout', { method: 'POST', token });

export const updateProfile = (token, changes) => apiJson('/api/user/me', { method: 'PUT', body: changes, token });

export const changePassword = (token, currentPassword, newPassword) =>
  apiJson('/api/auth/password', {
    method: 'POST',
    body: { current_password: currentPassword, new_password: newPassword },
    token,
  });

export const deleteAccount = (token, password) =>
  apiJson('/api/auth/account', { method: 'DELETE', body: { password }, token });
