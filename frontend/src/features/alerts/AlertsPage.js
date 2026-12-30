'use client';

import { useCallback, useEffect, useState } from 'react';
import Card, { CardHeader } from '@/components/Card';
import { SelectField, TextField } from '@/components/fields';
import LanguageButtons from '@/components/LanguageButtons';
import PageHeader from '@/components/PageHeader';
import { useToast } from '@/components/Toast';
import { fetchHazardTypes } from '@/features/hazards/hazards-api';
import { useHazardAdvisory } from '@/features/hazards/useHazardAdvisory';
import { useHazardProfile } from '@/features/hazards/useHazardProfile';
import { loadLastPlace } from '@/features/places/last-place';
import LocationBar from '@/features/places/LocationBar';
import { ROLES } from '@/lib/constants';
import { hazardMeta } from '@/lib/hazard-meta';
import { placeLabel } from '@/lib/place';
import AlertHistory from './AlertHistory';
import { fetchAlertHistory, sendHazardAlert } from './alerts-api';
import HazardChooser from './HazardChooser';
import { parsePhoneNumbers } from './phone-numbers';
import SmsPreview from './SmsPreview';

/**
 * Sending an advisory to a phone: pick the hazard, then the place, and see the
 * exact message before it goes.
 */
export default function AlertsPage() {
  const { notify } = useToast();
  const [hazards, hazard, setHazard] = useHazardChoice();
  const { place, profile, loading: assessing, choose } = useHazardProfile();
  const [history, reloadHistory] = useAlertHistory();

  const [role, setRole] = useState('general');
  const [wantedLanguage, setWantedLanguage] = useState('en');
  const [phoneNumbers, setPhoneNumbers] = useState('');
  const [sending, setSending] = useState(false);

  // Only the languages spoken at the place are offered.
  const languages = profile?.languages?.length ? profile.languages : ['en'];
  const language = languages.includes(wantedLanguage) ? wantedLanguage : 'en';

  const relevant = Boolean(profile?.hazards.some((risk) => risk.hazard === hazard));
  const message = useHazardAdvisory({ hazard: relevant ? hazard : null, place, role, language });
  const canSend = Boolean(message.data?.sms_text) && !message.loading && !message.failed && !sending;

  useEffect(() => {
    const lastPlace = loadLastPlace();
    if (lastPlace) choose(lastPlace);
  }, [choose]);

  async function send() {
    let numbers;
    try {
      numbers = parsePhoneNumbers(phoneNumbers);
    } catch (error) {
      notify({ type: 'error', title: 'Check the phone numbers', message: error.message });
      return;
    }

    setSending(true);
    try {
      const alert = { hazard, place, role, language, phoneNumbers: numbers };
      const { success, message: outcome } = await sendHazardAlert(alert);
      notify({
        type: success ? 'success' : 'error',
        title: success ? 'Alert queued' : 'Not sent',
        message: outcome,
      });
      reloadHistory();
    } catch (error) {
      notify({ type: 'error', title: 'Send failed', message: error.message });
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="page-container">
      <PageHeader title="Alerts">
        Send a plain-language advisory to a phone, for any hazard, anywhere. Pick the hazard, then
        the place.
      </PageHeader>

      <div className="grid-2col">
        <Card>
          <CardHeader title="1 · Choose a hazard" />
          <HazardChooser hazards={hazards} value={hazard} onChange={setHazard} />

          <CardHeader title="2 · Choose a place" className="alert-step" />
          <LocationBar location={place} onSelect={choose} busy={assessing} />
          {profile && !relevant && (
            <div className="notice notice--warn alert-irrelevant" role="status">
              {hazardMeta(hazard).label} is not a relevant hazard at {placeLabel(place)} — Tayari
              found no physical basis for it there, so there is nothing to warn about. Choose a
              different hazard or place.
            </div>
          )}

          <CardHeader title="3 · Who it is for" className="alert-step" />
          <SelectField id="alert-role" label="Audience" options={ROLES} value={role} onChange={setRole} />
          <LanguageButtons languages={languages} value={language} onChange={setWantedLanguage} />
          <TextField
            id="phones"
            label="Phone number(s)"
            hint="International format. Separate several with commas. Each number can receive one alert every five minutes."
            placeholder="+254712345678, +252612345678"
            value={phoneNumbers}
            onChange={setPhoneNumbers}
          />

          <button
            type="button"
            className="btn btn-primary btn-lg btn-block alert-send"
            onClick={send}
            disabled={!canSend}
          >
            {sending ? 'Sending…' : 'Send advisory'}
          </button>
        </Card>

        <SmsPreview message={message} />
      </div>

      <AlertHistory alerts={history} />
    </div>
  );
}

/** The hazards on offer, and the chosen one: /alerts?hazard=… or the first. */
function useHazardChoice() {
  const [hazards, setHazards] = useState([]);
  const [hazard, setHazard] = useState(null);

  useEffect(() => {
    fetchHazardTypes()
      .then((types) => {
        const names = types.map((type) => type.hazard);
        const linked = new URLSearchParams(window.location.search).get('hazard');
        setHazards(names);
        setHazard(names.includes(linked) ? linked : names[0]);
      })
      .catch(() => {});
  }, []);

  return [hazards, hazard, setHazard];
}

function useAlertHistory() {
  const [alerts, setAlerts] = useState([]);

  const reload = useCallback(() => {
    fetchAlertHistory()
      .then(setAlerts)
      .catch(() => {});
  }, []);

  useEffect(reload, [reload]);

  return [alerts, reload];
}
