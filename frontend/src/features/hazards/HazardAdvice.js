import { useState } from 'react';
import Card from '@/components/Card';
import LanguageButtons from '@/components/LanguageButtons';
import Loading from '@/components/Loading';
import { SelectField } from '@/components/fields';
import { useAuth } from '@/features/account/AuthProvider';
import AdvisoryText, { LanguageFallbackNote } from '@/features/advice/AdvisoryText';
import ListenButton from '@/features/advice/ListenButton';
import ShareButton from '@/features/advice/ShareButton';
import { ROLES } from '@/lib/constants';
import { placeQuery } from '@/lib/place';
import { savePrefs, startingLanguage, startingRole } from '@/lib/prefs';
import { queryString } from '@/lib/text';
import { useHazardAdvisory } from './useHazardAdvisory';

/**
 * What to do about one hazard, for the chosen reader and language.
 *
 * Written when this opens rather than with the profile. Generating nine
 * advisories in every language for every page view would exhaust the model quota
 * in minutes and slow the profile down for everyone, and the reader only ever
 * wants prose for the hazard they actually opened.
 */
export default function HazardAdvice({ risk, place, languages }) {
  const { user } = useAuth();
  const [role, setRole] = useState(() => startingRole(user?.preferred_role));
  const [language, setLanguage] = useState(() => startingLanguage(languages, user?.preferred_language));
  const { data, loading, failed } = useHazardAdvisory({ hazard: risk.hazard, place, role, language });

  function chooseRole(value) {
    setRole(value);
    savePrefs({ role: value });
  }

  function chooseLanguage(value) {
    setLanguage(value);
    savePrefs({ language: value });
  }

  return (
    <Card title="What to do" aside={loading && <span className="card-subtitle">Writing…</span>}>
      <div className="advisory-controls">
        <SelectField id="hazard-role" label="Written for" options={ROLES} value={role} onChange={chooseRole} />
        <LanguageButtons languages={languages} value={language} onChange={chooseLanguage} />
      </div>

      {failed && (
        <div className="notice notice--error" role="alert">
          The advisory could not be generated. The measurements below are still current.
        </div>
      )}

      {loading && !data && <Loading />}
      {data && <Advisory data={data} level={risk.risk_level} place={place} />}
    </Card>
  );
}

function Advisory({ data, level, place }) {
  const { advisory, speech, sms_text: smsText } = data;

  return (
    <div className={`advisory-card advisory-card--${level.toLowerCase()}`}>
      <AdvisoryText
        advisory={advisory}
        tools={
          <>
            <ListenButton
              language={advisory.language}
              country={place.country_code}
              parts={[advisory.title, advisory.body, ...advisory.actions]}
              speech={speech}
            />
            <ShareButton title={advisory.title} text={shareText(smsText, place)} />
          </>
        }
      />
      <LanguageFallbackNote written={advisory.language} requested={advisory.requested_language} />
      <p className="advisory-ai-note">
        {advisory.ai_generated
          ? 'Written by AI from the measurements above. AI can make mistakes — the measurements and the official sources are the record.'
          : 'Standard safety guidance, written and reviewed by people. The AI writer was unavailable.'}
      </p>
    </div>
  );
}

/** The advice as one message, with a link that opens the same place. */
function shareText(smsText, place) {
  return smsText && `${smsText}\n\n${window.location.origin}/?${queryString(placeQuery(place))}`;
}
