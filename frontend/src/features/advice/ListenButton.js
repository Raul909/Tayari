import Icon from '@/components/Icon';
import { useReadAloud } from './useReadAloud';

const LABELS = { idle: 'Listen', loading: 'Loading', playing: 'Stop' };

/**
 * Reads advice aloud, in the accent of the place it is about.
 *
 * For people who cannot read, or cannot read this language well, hearing the
 * advice is the difference between a warning and a wall of text. The button
 * appears only when some voice speaks the language: a Somali advisory read in
 * an English voice would be worse than no voice at all.
 */
export default function ListenButton({ parts, language, country, speech }) {
  const { available, state, toggle } = useReadAloud({ parts, language, country, speech });
  if (!available) return null;

  return (
    <button
      type="button"
      className="btn btn-secondary btn-sm listen-button"
      onClick={toggle}
      aria-pressed={state !== 'idle'}
      aria-busy={state === 'loading'}
    >
      <Icon name={state === 'idle' ? 'volume_up' : 'stop'} size={18} />
      {LABELS[state]}
    </button>
  );
}
