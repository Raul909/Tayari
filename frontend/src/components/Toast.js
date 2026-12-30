'use client';

import { createContext, useCallback, useContext, useMemo, useState } from 'react';

const VISIBLE_MS = 5000;

const ToastContext = createContext(null);

/** Short messages in a corner of the screen. They leave by themselves, or on a click. */
export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);

  const dismiss = useCallback((id) => {
    setToasts((previous) => previous.filter((toast) => toast.id !== id));
  }, []);

  const notify = useCallback(
    ({ type, title, message }) => {
      const id = Date.now() + Math.random();
      setToasts((previous) => [...previous, { id, type, title, message }]);
      setTimeout(() => dismiss(id), VISIBLE_MS);
    },
    [dismiss]
  );

  const value = useMemo(() => ({ notify }), [notify]);

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div className="toast-stack" role="region" aria-label="Notifications">
        {toasts.map(({ id, type, title, message }) => (
          <div
            key={id}
            className={`toast toast--${type}`}
            role={type === 'error' ? 'alert' : 'status'}
            onClick={() => dismiss(id)}
          >
            <div className="toast-title">{title}</div>
            <div className="toast-message">{message}</div>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

/** `notify({ type: 'success' | 'error', title, message })`. */
export function useToast() {
  const context = useContext(ToastContext);
  if (!context) throw new Error('useToast must be inside ToastProvider');
  return context;
}
