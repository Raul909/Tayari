import { useId } from 'react';
import Icon from '@/components/Icon';
import { useEscapeKey } from '@/hooks/useEscapeKey';

/** A dialog over the page. Closes on Escape, on the close button and on a click beside it. */
export default function Modal({ title, onClose, children }) {
  const titleId = useId();
  useEscapeKey(onClose);

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div
        className="modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        onClick={(event) => event.stopPropagation()}
      >
        <div className="modal-head">
          <h2 id={titleId} className="modal-title">
            {title}
          </h2>
          <button type="button" className="icon-button" onClick={onClose} aria-label="Close">
            <Icon name="close" size={20} />
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}
