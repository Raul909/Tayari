import { languageName, textDirection } from '@/lib/constants';

/**
 * The words of an advisory: title, explanation and numbered steps, in the
 * language and direction they were written in. `tools` go beside the title.
 */
export default function AdvisoryText({ advisory, tools }) {
  // The language actually written, which can differ from the one asked for.
  const script = { lang: advisory.language, dir: textDirection(advisory.language) };
  const title = (
    <h3 className="advisory-title" {...script}>
      {advisory.title}
    </h3>
  );

  return (
    <>
      {tools ? (
        <div className="advisory-head">
          {title}
          <div className="advisory-tools">{tools}</div>
        </div>
      ) : (
        title
      )}
      <p className="advisory-body" {...script}>
        {advisory.body}
      </p>
      {advisory.actions?.length > 0 && (
        <ul className="advisory-actions" {...script}>
          {advisory.actions.map((action) => (
            <li key={action}>{action}</li>
          ))}
        </ul>
      )}
    </>
  );
}

/**
 * Says so when the advice could not be written in the language that was asked
 * for. Handing someone English while implying it is their language is the worse
 * failure of the two.
 */
export function LanguageFallbackNote({ written, requested }) {
  if (!written || !requested || written === requested) return null;
  return (
    <p className="advisory-fallback-note" role="status">
      This advisory could not be written reliably in {languageName(requested)}, so it is shown in{' '}
      {languageName(written)} instead.
    </p>
  );
}
