import { useCallback, useRef, useState } from 'react';
import Icon from '@/components/Icon';
import { useToast } from '@/components/Toast';
import { useEscapeKey } from '@/hooks/useEscapeKey';
import { useOutsideClick } from '@/hooks/useOutsideClick';
import AccountSettings from './AccountSettings';
import AuthModal from './AuthModal';
import { useAuth } from './AuthProvider';

/** Header account control: "Sign in" for guests, an account menu otherwise. */
export default function UserMenu() {
  const { user, signInOpen, openSignIn, closeSignIn } = useAuth();
  if (user) return <AccountMenu user={user} />;

  return (
    <>
      <button type="button" className="btn btn-secondary btn-sm" onClick={openSignIn}>
        Sign in
      </button>
      {signInOpen && <AuthModal onClose={closeSignIn} />}
    </>
  );
}

function AccountMenu({ user }) {
  const { logout } = useAuth();
  const { notify } = useToast();
  const [open, setOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const container = useRef(null);

  const close = useCallback(() => setOpen(false), []);
  useOutsideClick(container, close, open);
  useEscapeKey(close, open);

  function openSettings() {
    close();
    setSettingsOpen(true);
  }

  async function signOut() {
    close();
    await logout();
    notify({
      type: 'success',
      title: 'Signed out',
      message: 'Your account data was removed from this device.',
    });
  }

  return (
    <div className="user-menu" ref={container}>
      <button
        type="button"
        className="user-button"
        onClick={() => setOpen((wasOpen) => !wasOpen)}
        aria-haspopup="menu"
        aria-expanded={open}
      >
        <Icon name="person" size={18} />
        <span className="user-button-name">{user.display_name || user.email}</span>
      </button>

      {open && (
        <div className="user-dropdown" role="menu">
          <div className="user-dropdown-who">
            <strong>{user.display_name || 'Your account'}</strong>
            <span>{user.email}</span>
          </div>
          <button type="button" role="menuitem" className="user-dropdown-item" onClick={openSettings}>
            <Icon name="person" size={18} /> Account settings
          </button>
          <button type="button" role="menuitem" className="user-dropdown-item" onClick={signOut}>
            <Icon name="logout" size={18} /> Sign out
          </button>
        </div>
      )}

      {settingsOpen && <AccountSettings onClose={() => setSettingsOpen(false)} />}
    </div>
  );
}
