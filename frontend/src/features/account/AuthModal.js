import { useEffect, useRef, useState } from 'react';
import Modal from '@/components/Modal';
import { SelectField, TextField } from '@/components/fields';
import { LANGUAGES, MIN_PASSWORD_LENGTH, ROLES } from '@/lib/constants';
import { useAuth } from './AuthProvider';
import { fetchCapabilities } from './account-api';

const TITLES = {
  login: 'Sign in',
  register: 'Create an account',
  forgot: 'Reset your password',
  sent: 'Check your email',
};

const SUBMIT_LABELS = {
  login: 'Sign in',
  register: 'Create account',
  forgot: 'Send reset link',
};

/**
 * Sign in / create an account / ask for a reset link.
 *
 * An account is optional. What it adds is said in one line at the top, because
 * "why would I sign up for a warning app?" is the question people actually
 * have at this point.
 */
export default function AuthModal({ onClose }) {
  const { login, register, requestPasswordReset } = useAuth();
  const [view, setView] = useState('login'); // a key of TITLES
  const [form, setForm] = useState({
    email: '',
    password: '',
    displayName: '',
    role: 'general',
    language: 'en',
  });
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);
  const [canEmailReset, setCanEmailReset] = useState(false);
  const firstField = useRef(null);

  const registering = view === 'register';
  const set = (field) => (value) => setForm((previous) => ({ ...previous, [field]: value }));

  useEffect(() => {
    fetchCapabilities()
      .then((capabilities) => setCanEmailReset(capabilities.password_reset_email))
      .catch(() => {});
  }, []);

  useEffect(() => {
    firstField.current?.focus();
  }, [view]);

  function go(next) {
    setError(null);
    setView(next);
  }

  async function submit(event) {
    event.preventDefault();
    setError(null);
    setLoading(true);
    try {
      if (view === 'forgot') {
        await requestPasswordReset(form.email);
        setView('sent');
        return;
      }
      if (registering) await register(form);
      else await login(form.email, form.password);
      onClose();
    } catch (failure) {
      setError(failure.message || 'Something went wrong. Try again.');
    } finally {
      setLoading(false);
    }
  }

  if (view === 'sent') {
    return (
      <Modal title={TITLES.sent} onClose={onClose}>
        <div className="modal-body">
          <p>
            If <strong>{form.email}</strong> has an account, a reset link is on its way. It works for
            30 minutes.
          </p>
          <button type="button" className="btn btn-secondary btn-block" onClick={() => go('login')}>
            Back to sign in
          </button>
        </div>
      </Modal>
    );
  }

  const resetUnavailable = view === 'forgot' && !canEmailReset;

  return (
    <Modal title={TITLES[view]} onClose={onClose}>
      {view !== 'forgot' && (
        <p className="modal-lead">
          Everything in Tayari works without an account. With one, your places, alert settings and
          conversations with the assistant follow you to any device.
        </p>
      )}
      {view === 'login' && (
        <p className="modal-note">
          Made an account before 30 November 2026? Those accounts could not be moved to
          Tayari&apos;s new sign-in, so please create a new one. It takes a few seconds.
        </p>
      )}

      <form className="modal-body" onSubmit={submit}>
        {error && (
          <p className="field-error" role="alert">
            {error}
          </p>
        )}

        {registering && (
          <TextField
            id="auth-name"
            label="Name"
            optional
            ref={firstField}
            autoComplete="name"
            maxLength={120}
            value={form.displayName}
            onChange={set('displayName')}
          />
        )}

        <TextField
          id="auth-email"
          label="Email"
          type="email"
          ref={registering ? undefined : firstField}
          autoComplete="email"
          required
          value={form.email}
          onChange={set('email')}
        />

        {view !== 'forgot' && (
          <TextField
            id="auth-password"
            label="Password"
            type="password"
            hint={registering && `At least ${MIN_PASSWORD_LENGTH} characters.`}
            autoComplete={registering ? 'new-password' : 'current-password'}
            required
            minLength={registering ? MIN_PASSWORD_LENGTH : undefined}
            value={form.password}
            onChange={set('password')}
          />
        )}

        {registering && (
          <div className="form-row">
            <SelectField id="auth-role" label="I am" options={ROLES} value={form.role} onChange={set('role')} />
            <SelectField
              id="auth-lang"
              label="Language"
              options={LANGUAGES}
              value={form.language}
              onChange={set('language')}
            />
          </div>
        )}

        {resetUnavailable && (
          <p className="notice">
            Reset by email is not switched on yet. Use the Feedback button to ask for help getting
            back into your account.
          </p>
        )}

        <button type="submit" className="btn btn-primary btn-block" disabled={loading || resetUnavailable}>
          {loading ? 'Please wait…' : SUBMIT_LABELS[view]}
        </button>

        <div className="modal-switch">
          {view === 'login' ? (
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
          ) : (
            <span>
              Have an account?{' '}
              <button type="button" className="link-button" onClick={() => go('login')}>
                Sign in
              </button>
            </span>
          )}
        </div>
      </form>
    </Modal>
  );
}
