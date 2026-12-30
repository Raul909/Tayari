import { useEffect, useState } from 'react';
import Icon from '@/components/Icon';

const COPIED_MS = 2500;

/**
 * Passes the advice on. Warnings travel from person to person far more than
 * from an app to a person: one phone in a household or a WhatsApp group
 * reaches everyone in it. Uses the phone's own share sheet (WhatsApp, SMS,
 * any messaging app) where there is one, and copies the text where there is
 * not.
 */
export default function ShareButton({ text, title }) {
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!copied) return undefined;
    const timer = setTimeout(() => setCopied(false), COPIED_MS);
    return () => clearTimeout(timer);
  }, [copied]);

  if (!text) return null;

  async function share() {
    if (navigator.share) {
      try {
        await navigator.share({ title, text });
        return;
      } catch (error) {
        if (error.name === 'AbortError') return; // the person closed the sheet
      }
    }
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
    } catch {
      /* no clipboard access: nothing more we can do */
    }
  }

  return (
    <button type="button" className="btn btn-secondary btn-sm listen-button" onClick={share}>
      <Icon name={copied ? 'check' : 'share'} size={18} />
      {copied ? 'Copied' : 'Share'}
    </button>
  );
}
