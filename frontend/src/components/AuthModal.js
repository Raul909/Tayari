'use client';

import { useEffect, useRef, useState } from 'react';
import Icon from '@/components/Icon';
import { useAuth } from '@/lib/auth';
import { apiFetch } from '@/lib/http';
import { LANGUAGES, ROLES } from '@/lib/constants';

/**
 * Sign in / create an account / ask for a reset link.
 *
 * An account is optional. What it adds is said in one line at the top, because
 * "why would I sign up for a warning app?" is the question people actually
 * have at this point.
 */
export default function AuthModal({ onClose }) {
  const [view, setView] = useState('login'); // login | register | forgot | sent
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [displayName, setDisplayName] = useState('');
  const [role, setRole] = useState('general');
  const [language, setLanguage] = useState('en');
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);
  const [resetAvailable, setResetAvailable] = useState(false);
  const { login, register, requestPasswordReset } = useAuth();
  const mounted = useRef(true);
  const firstField = useRef(null);

  // Set on mount as well as cleared on unmount: React runs effects twice in
  // development, and a ref that is only ever cleared stays false after the
  // first pass — every error then went unshown and the button stayed on
  // "Please wait…".
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  useEffect(() => {
    apiFetch('/api/auth/capabilities')
      .then((r) => (r.ok ? r.json() : null))
      .then((c) => mounted.current && setResetAvailable(!!c?.password_reset_email))
      .catch(() => {});
  }, []);

  useEffect(() => {
    firstField.current?.focus();
    const onKey = (e) => e.key === 'Escape' && onClose();
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [view, onClose]);

  function go(next) {
    setError(null);
    setView(next);
  }

  async function submit(e) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      if (view === 'login') {
        await login(email, password);
        onClose();
      } else if (view === 'register') {
        await register({ email, password, displayName, role, language });
        onClose();
      } else if (view === 'forgot') {
        await requestPasswordReset(email);
        if (mounted.current) setView('sent');
      }
    } catch (err) {
      if (mounted.current) setError(err.message || 'Something went wrong. Try again.');
    } finally {
      if (mounted.current) setLoading(false);
    }
  }

  const title = {
    login: 'Sign in',
    register: 'Create an account',
    forgot: 'Reset your password',
    sent: 'Check your email',
  }[view];

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div
        className="modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="auth-title"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="modal-head">
          <h2 id="auth-title" className="modal-title">{title}</h2>
          <button type="button" className="icon-button" onClick={onClose} aria-label="Close">
            <Icon name="close" size={20} />
          </button>
        </div>

        {(view === 'login' || view === 'register') && (
          <p className="modal-lead">
            Everything in Tayari works without an account. With one, your places, alert
            settings and conversations with the assistant follow you to any device.
          </p>
        )}
        {view === 'login' && (
          <p className="modal-note">
            Made an account before 30 November 2026? Those accounts could not be moved to
            Tayari&apos;s new sign-in, so please create a new one. It takes a few seconds.
          </p>
        )}

        {view === 'sent' ? (
          <div className="modal-body">
            <p>
              If <strong>{email}</strong> has an account, a reset link is on its way. It works
              for 30 minutes.
            </p>
            <button type="button" className="btn btn-secondary btn-block" onClick={() => go('login')}>
              Back to sign in
            </button>
          </div>
        ) : (
          <form className="modal-body" onSubmit={submit} noValidate={false}>
            {error && (
              <p className="field-error" role="alert">
                {error}
              </p>
            )}

            {view === 'register' && (
              <div className="form-group">
                <label className="form-label" htmlFor="auth-name">Name <span className="form-optional">(optional)</span></label>
                <input
                  id="auth-name"
                  ref={firstField}
                  className="form-input"
                  type="text"
                  autoComplete="name"
                  maxLength={120}
                  value={displayName}
                  onChange={(e) => setDisplayName(e.target.value)}
                />
              </div>
            )}

            <div className="form-group">
              <label className="form-label" htmlFor="auth-email">Email</label>
              <input
                id="auth-email"
                ref={view === 'register' ? undefined : firstField}
                className="form-input"
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </div>

            {view !== 'forgot' && (
              <div className="form-group">
                <label className="form-label" htmlFor="auth-password">Password</label>
                <input
                  id="auth-password"
                  className="form-input"
                  type="password"
                  autoComplete={view === 'register' ? 'new-password' : 'current-password'}
                  required
                  minLength={view === 'register' ? 8 : 1}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                />
                {view === 'register' && <p className="form-hint">At least 8 characters.</p>}
              </div>
            )}

            {view === 'register' && (
              <div className="form-row">
                <div className="form-group">
                  <label className="form-label" htmlFor="auth-role">I am</label>
                  <select id="auth-role" className="form-select" value={role} onChange={(e) => setRole(e.target.value)}>
                    {ROLES.map((r) => (
                      <option key={r.value} value={r.value}>{r.label}</option>
                    ))}
                  </select>
                </div>
                <div className="form-group">
                  <label className="form-label" htmlFor="auth-lang">Language</label>
                  <select id="auth-lang" className="form-select" value={language} onChange={(e) => setLanguage(e.target.value)}>
                    {LANGUAGES.map((l) => (
                      <option key={l.value} value={l.value}>{l.label}</option>
                    ))}
                  </select>
                </div>
              </div>
            )}

            {view === 'forgot' && !resetAvailable && (
              <p className="notice">
                Reset by email is not switched on yet. Use the Feedback button to ask for help
                getting back into your account.
              </p>
            )}

            <button
              type="submit"
              className="btn btn-primary btn-block"
              disabled={loading || (view === 'forgot' && !resetAvailable)}
            >
              {loading
                ? 'Please wait…'
                : view === 'login'
                  ? 'Sign in'
                  : view === 'register'
                    ? 'Create account'
                    : 'Send reset link'}
            </button>

            <div className="modal-switch">
              {view === 'login' && (
                <>
                  <span>
                    New here?{' '}
                    <button type="button" className="link-button" onClick={() => go('register')}>
                      Create an account
                    </button>
                  </span>
                  <button type="button" className="link-button" onClick={() => go('forgot')}>
                    Forgot password?
                  </button>
                </>
              )}
              {view !== 'login' && (
                <span>
                  Have an account?{' '}
                  <button type="button" className="link-button" onClick={() => go('login')}>
                    Sign in
                  </button>
                </span>
              )}
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
