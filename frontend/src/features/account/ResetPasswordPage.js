'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { TextField } from '@/components/fields';
import { MIN_PASSWORD_LENGTH } from '@/lib/constants';
import { useAuth } from './AuthProvider';
import styles from './ResetPasswordPage.module.css';

const REDIRECT_AFTER_MS = 3000;

/** Where the emailed link lands: /reset-password?token=… (a single-use token). */
export default function ResetPasswordPage() {
  const { resetPassword } = useAuth();
  const router = useRouter();
  const [password, setPassword] = useState('');
  const [confirmation, setConfirmation] = useState('');
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);
  const [done, setDone] = useState(false);

  async function submit(event) {
    event.preventDefault();
    if (password !== confirmation) {
      setError('Passwords do not match');
      return;
    }
    setError(null);
    setLoading(true);
    try {
      const token = new URLSearchParams(window.location.search).get('token');
      if (!token) throw new Error('This page needs the link from your reset email.');
      await resetPassword(token, password);
      setDone(true);
      setTimeout(() => router.push('/'), REDIRECT_AFTER_MS);
    } catch (failure) {
      setError(failure.message || 'An error occurred while resetting password');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className={styles.container}>
      <div className={styles.card}>
        <h1 className={styles.title}>Reset Password</h1>

        {done ? (
          <div className="notice notice--success" style={{ textAlign: 'center' }}>
            Password updated successfully! Redirecting to home...
          </div>
        ) : (
          <form className={styles.form} onSubmit={submit}>
            {error && <div className="notice notice--error">{error}</div>}

            <TextField
              id="new-password"
              label="New Password"
              type="password"
              autoComplete="new-password"
              required
              minLength={MIN_PASSWORD_LENGTH}
              value={password}
              onChange={setPassword}
            />
            <TextField
              id="confirm-password"
              label="Confirm Password"
              type="password"
              autoComplete="new-password"
              required
              minLength={MIN_PASSWORD_LENGTH}
              value={confirmation}
              onChange={setConfirmation}
            />

            <button type="submit" className={`btn btn-primary ${styles.submitButton}`} disabled={loading}>
              {loading ? 'Updating...' : 'Update Password'}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
