import { useId } from 'react';
import { languageName, nativeLanguageName } from '@/lib/constants';

/**
 * A button for each language, named in that language.
 *
 * Offer only the languages the API says are spoken at the place: a Somali button
 * in Peru would push the English version out of view. With one language there
 * is nothing to choose, so nothing is shown.
 */
export default function LanguageButtons({ languages, value, onChange }) {
  const labelId = useId();
  if (!languages || languages.length < 2) return null;

  return (
    <div className="form-group">
      <span className="form-label" id={labelId}>
        Language
      </span>
      <div className="lang-selector" role="group" aria-labelledby={labelId}>
        {languages.map((code) => (
          <button
            key={code}
            type="button"
            className={`lang-btn ${value === code ? 'active' : ''}`}
            aria-pressed={value === code}
            lang={code}
            title={languageName(code)}
            onClick={() => onChange(code)}
          >
            {nativeLanguageName(code)}
          </button>
        ))}
      </div>
    </div>
  );
}
