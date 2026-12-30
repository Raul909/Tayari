import { useState } from 'react';
import Modal from '@/components/Modal';
import { useToast } from '@/components/Toast';
import { SelectField, TextField } from '@/components/fields';
import { LANGUAGES, MIN_PASSWORD_LENGTH, ROLES } from '@/lib/constants';
import { useAuth } from './AuthProvider';

/** The signed-in person's details, password, and the way to delete the account. */
export default function AccountSettings({ onClose }) {
  return (
    <Modal title="Account settings" onClose={onClose}>
      <div className="modal-body">
        <ProfileForm />
        <PasswordForm />
        <DeleteAccountForm />
      </div>
    </Modal>
  );
}

/** One section of the dialog: its own form, with its own error and busy state. */
function SettingsForm({ title, submitLabel, busyLabel, submitClass, done, onSubmit, children }) {
  const { notify } = useToast();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await onSubmit();
      notify({ type: 'success', ...done });
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="modal-section" onSubmit={submit}>
      <h3 className="modal-subtitle">{title}</h3>
      {children}
      {error && (
        <p className="field-error" role="alert">
          {error}
        </p>
      )}
      <button type="submit" className={`btn ${submitClass}`} disabled={busy}>
        {busy ? busyLabel : submitLabel}
      </button>
    </form>
  );
}

function ProfileForm() {
  const { user, updateProfile } = useAuth();
  const [name, setName] = useState(user.display_name || '');
  const [role, setRole] = useState(user.preferred_role || 'general');
  const [language, setLanguage] = useState(user.preferred_language || 'en');

  return (
    <SettingsForm
      title="About you"
      submitLabel="Save"
      busyLabel="Saving…"
      submitClass="btn-primary"
      done={{ title: 'Saved', message: 'Advice will now be written for you.' }}
      onSubmit={() =>
        updateProfile({ display_name: name || null, preferred_role: role, preferred_language: language })
      }
    >
      <TextField id="account-name" label="Name" maxLength={120} value={name} onChange={setName} />
      <div className="form-row">
        <SelectField id="account-role" label="I am" options={ROLES} value={role} onChange={setRole} />
        <SelectField
          id="account-language"
          label="Language"
          options={LANGUAGES}
          value={language}
          onChange={setLanguage}
        />
      </div>
    </SettingsForm>
  );
}

function PasswordForm() {
  const { changePassword } = useAuth();
  const [current, setCurrent] = useState('');
  const [next, setNext] = useState('');

  return (
    <SettingsForm
      title="Password"
      submitLabel="Change password"
      busyLabel="Changing…"
      submitClass="btn-secondary"
      done={{ title: 'Password changed', message: 'Other devices were signed out.' }}
      onSubmit={async () => {
        await changePassword(current, next);
        setCurrent('');
        setNext('');
      }}
    >
      <TextField
        id="account-password"
        label="Current password"
        type="password"
        autoComplete="current-password"
        required
        value={current}
        onChange={setCurrent}
      />
      <TextField
        id="account-new-password"
        label="New password"
        type="password"
        autoComplete="new-password"
        minLength={MIN_PASSWORD_LENGTH}
        required
        value={next}
        onChange={setNext}
      />
    </SettingsForm>
  );
}

function DeleteAccountForm() {
  const { deleteAccount } = useAuth();
  const [password, setPassword] = useState('');

  return (
    <SettingsForm
      title="Delete account"
      submitLabel="Delete my account"
      busyLabel="Deleting…"
      submitClass="btn-danger"
      done={{ title: 'Account deleted', message: 'Everything stored for it has been removed.' }}
      onSubmit={() => deleteAccount(password)}
    >
      <p className="form-hint">
        Removes your saved places, alert settings and assistant history. Community reports you
        posted stay, as they were never tied to your account.
      </p>
      <TextField
        id="account-delete-password"
        label="Your password, to confirm"
        type="password"
        autoComplete="current-password"
        required
        value={password}
        onChange={setPassword}
      />
    </SettingsForm>
  );
}
