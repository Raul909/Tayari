import { useEffect, useState } from 'react';
import Card from '@/components/Card';
import { TextAreaField, TextField } from '@/components/fields';
import { useToast } from '@/components/Toast';
import { loadLastPlace } from '@/features/places/last-place';
import LocationBar from '@/features/places/LocationBar';
import { REPORT_STATUSES } from '@/lib/constants';
import { nearestBasin } from './nearest-basin';
import PhotoField from './PhotoField';
import { submitReport } from './reports-api';

export default function ReportForm({ onSent }) {
  const { notify } = useToast();
  const [place, setPlace] = useState(null);
  const [status, setStatus] = useState(REPORT_STATUSES[0].value);
  const [photo, setPhoto] = useState(null);
  const [description, setDescription] = useState('');
  const [name, setName] = useState('');
  const [submitting, setSubmitting] = useState(false);

  // Start from the place last looked at, which is shown on the form. Never ask
  // for the device's location on opening the page, and never guess a place: a
  // report could then be pinned to the wrong country without anyone noticing.
  useEffect(() => {
    // Reading localStorage is the external-system sync this rule allows.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setPlace(loadLastPlace());
  }, []);

  async function submit(event) {
    event.preventDefault();
    setSubmitting(true);
    try {
      const report = {
        basin_id: nearestBasin(place).id,
        status,
        latitude: place.latitude,
        longitude: place.longitude,
        description: description || null,
        reporter_name: name || null,
      };
      const { id } = await submitReport(report, photo);
      notify({
        type: 'success',
        title: 'Report sent — thank you',
        message: `Report #${id} is now visible to coordinators and neighbours.`,
      });
      setDescription('');
      setPhoto(null);
      onSent();
    } catch (error) {
      notify({ type: 'error', title: 'Could not send', message: error.message });
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Card>
      <form onSubmit={submit} className="report-form">
        <Step number={1} title="Where are you?">
          <LocationBar location={place} onSelect={setPlace} currentLabel="Reporting from" />
        </Step>

        <Step number={2} title="What is happening?">
          <StatusOptions value={status} onChange={setStatus} />
        </Step>

        <Step number={3} title="Add details" optional>
          <PhotoField photo={photo} onChange={setPhoto} />
          <TextAreaField
            id="desc"
            label="What do you see?"
            placeholder="e.g. Water is over the road by the market bridge"
            rows={3}
            value={description}
            onChange={setDescription}
          />
          <TextField
            id="reporter"
            label="Your name"
            autoComplete="name"
            placeholder="e.g. Ahmed"
            value={name}
            onChange={setName}
          />
        </Step>

        <button type="submit" className="btn btn-primary btn-lg" disabled={submitting || !place}>
          {submitting && 'Sending…'}
          {!submitting && (place ? 'Send report' : 'Choose a place to send')}
        </button>
      </form>
    </Card>
  );
}

function Step({ number, title, optional, children }) {
  return (
    <fieldset className="report-step">
      <legend className="report-step-title">
        <span className="report-step-num">{number}</span> {title}
        {optional && <span className="report-step-optional"> optional</span>}
      </legend>
      {children}
    </fieldset>
  );
}

function StatusOptions({ value, onChange }) {
  return (
    <div className="status-options">
      {REPORT_STATUSES.map((status) => (
        <button
          key={status.value}
          type="button"
          className={`status-option ${value === status.value ? 'active' : ''}`}
          style={{ '--status-color': status.color }}
          aria-pressed={value === status.value}
          onClick={() => onChange(status.value)}
        >
          {status.label}
        </button>
      ))}
    </div>
  );
}
