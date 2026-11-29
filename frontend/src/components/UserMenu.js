'use client';

import { useEffect, useRef, useState } from 'react';
import Icon from '@/components/Icon';
import AuthModal from '@/components/AuthModal';
import { useToast } from '@/components/Toast';
import { useAuth } from '@/lib/auth';
import { LANGUAGES, ROLES } from '@/lib/constants';

/** Header account control: "Sign in" for guests, an account menu otherwise. */
export default function UserMenu() {
  const { user, logout, signInOpen, openSignIn, closeSignIn } = useAuth();
  const [open, setOpen] = useState(false);
  const [settings, setSettings] = useState(false);
  const ref = useRef(null);
  const { notify } = useToast();

  useEffect(() => {
    if (!open) return;
    const onDown = (e) => ref.current && !ref.current.contains(e.target) && setOpen(false);
    const onKey = (e) => e.key === 'Escape' && setOpen(false);
    document.addEventListener('mousedown', onDown);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onDown);
      document.removeEventListener('keydown', onKey);
    };
  }, [open]);

  if (!user) {
    return (
      <>
        <button type="button" className="btn btn-secondary btn-sm" onClick={openSignIn}>
          Sign in
        </button>
        {signInOpen && <AuthModal onClose={closeSignIn} />}
      </>
    );
  }

  const name = user.display_name || user.email;

  return (
    <div className="user-menu" ref={ref}>
      <button
        type="button"
        className="user-button"
        onClick={() => setOpen((v) => !v)}
        aria-haspopup="menu"
        aria-expanded={open}
      >
        <Icon name="person" size={18} />
        <span className="user-button-name">{name}</span>
      </button>

      {open && (
        <div className="user-dropdown" role="menu">
          <div className="user-dropdown-who">
            <strong>{user.display_name || 'Your account'}</strong>
            <span>{user.email}</span>
          </div>
          <button
            type="button"
            role="menuitem"
            className="user-dropdown-item"
            onClick={() => {
              setOpen(false);
              setSettings(true);
            }}
          >
            <Icon name="person" size={18} /> Account settings
          </button>
          <button
            type="button"
            role="menuitem"
            className="user-dropdown-item"
            onClick={async () => {
              setOpen(false);
              await logout();
              notify({ type: 'success', title: 'Signed out', message: 'Your account data was removed from this device.' });
            }}
          >
            <Icon name="logout" size={18} /> Sign out
          </button>
        </div>
      )}

      {settings && <AccountSettings onClose={() => setSettings(false)} />}
    </div>
  );
}

function AccountSettings({ onClose }) {
  const { user, updateProfile, changePassword, deleteAccount } = useAuth();
  const { notify } = useToast();
  const [name, setName] = useState(user?.display_name || '');
  const [role, setRole] = useState(user?.preferred_role || 'general');
  const [language, setLanguage] = useState(user?.preferred_language || 'en');
  const [current, setCurrent] = useState('');
  const [next, setNext] = useState('');
  const [confirmDelete, setConfirmDelete] = useState('');
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState(null);

  async function run(what, fn) {
    setBusy(what);
    setError(null);
    try {
      await fn();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal" role="dialog" aria-modal="true" aria-labelledby="acct-title" onClick={(e) => e.stopPropagation()}>
        <div className="modal-head">
          <h2 id="acct-title" className="modal-title">Account settings</h2>
          <button type="button" className="icon-button" onClick={onClose} aria-label="Close">
            <Icon name="close" size={20} />
          </button>
        </div>
        <div className="modal-body">
          {error && <p className="field-error" role="alert">{error}</p>}

          <form
            className="modal-section"
            onSubmit={(e) => {
              e.preventDefault();
              run('profile', async () => {
                await updateProfile({ display_name: name || null, preferred_role: role, preferred_language: language });
                notify({ type: 'success', title: 'Saved', message: 'Advice will now be written for you.' });
              });
            }}
          >
            <h3 className="modal-subtitle">About you</h3>
            <div className="form-group">
              <label className="form-label" htmlFor="acct-name">Name</label>
              <input id="acct-name" className="form-input" value={name} maxLength={120} onChange={(e) => setName(e.target.value)} />
            </div>
            <div className="form-row">
              <div className="form-group">
                <label className="form-label" htmlFor="acct-role">I am</label>
                <select id="acct-role" className="form-select" value={role} onChange={(e) => setRole(e.target.value)}>
                  {ROLES.map((r) => <option key={r.value} value={r.value}>{r.label}</option>)}
                </select>
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="acct-lang">Language</label>
                <select id="acct-lang" className="form-select" value={language} onChange={(e) => setLanguage(e.target.value)}>
                  {LANGUAGES.map((l) => <option key={l.value} value={l.value}>{l.label}</option>)}
                </select>
              </div>
            </div>
            <button type="submit" className="btn btn-primary" disabled={busy === 'profile'}>
              {busy === 'profile' ? 'Saving…' : 'Save'}
            </button>
          </form>

          <form
            className="modal-section"
            onSubmit={(e) => {
              e.preventDefault();
              run('password', async () => {
                await changePassword(current, next);
                setCurrent('');
                setNext('');
                notify({ type: 'success', title: 'Password changed', message: 'Other devices were signed out.' });
              });
            }}
          >
            <h3 className="modal-subtitle">Password</h3>
            <div className="form-group">
              <label className="form-label" htmlFor="acct-cur">Current password</label>
              <input id="acct-cur" type="password" autoComplete="current-password" className="form-input" value={current} onChange={(e) => setCurrent(e.target.value)} required />
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="acct-new">New password</label>
              <input id="acct-new" type="password" autoComplete="new-password" minLength={8} className="form-input" value={next} onChange={(e) => setNext(e.target.value)} required />
            </div>
            <button type="submit" className="btn btn-secondary" disabled={busy === 'password'}>
              {busy === 'password' ? 'Changing…' : 'Change password'}
            </button>
          </form>

          <form
            className="modal-section modal-section--danger"
            onSubmit={(e) => {
              e.preventDefault();
              run('delete', async () => {
                await deleteAccount(confirmDelete);
                onClose();
                notify({ type: 'success', title: 'Account deleted', message: 'Everything stored for it has been removed.' });
              });
            }}
          >
            <h3 className="modal-subtitle">Delete account</h3>
            <p className="form-hint">
              Removes your saved places, alert settings and assistant history. Community reports
              you posted stay, as they were never tied to your account.
            </p>
            <div className="form-group">
              <label className="form-label" htmlFor="acct-del">Your password, to confirm</label>
              <input id="acct-del" type="password" autoComplete="current-password" className="form-input" value={confirmDelete} onChange={(e) => setConfirmDelete(e.target.value)} required />
            </div>
            <button type="submit" className="btn btn-danger" disabled={busy === 'delete'}>
              {busy === 'delete' ? 'Deleting…' : 'Delete my account'}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
