import Icon from '@/components/Icon';
import RiskLevel from '@/components/RiskLevel';
import { useToast } from '@/components/Toast';
import { hazardMeta, RISK_WORDS } from '@/lib/hazard-meta';
import { duration, timeOrDate } from '@/lib/time';

/** Older than this, an answer is a copy kept from before an outage, not a slow one. */
const STALE_AFTER_MINUTES = 10;

// How the time of the check is introduced, by where the answer came from.
const TIME_LABELS = { device: 'Saved copy · checked', server: 'Last good check ·' };

/** The answer in one look: the overall level, what it means, and the first thing to do. */
export default function StatusCard({ profile, minutesOld, loading, place, savedPlaces, onSelectHazard }) {
  const level = profile.overall_risk;
  const [mostUrgent] = profile.hazards;
  const timeLabel = TIME_LABELS[profile.source?.kind] || 'Checked';

  return (
    <div className={`status status--${level.toLowerCase()}`} role="status" aria-live="polite">
      <div className="status-row">
        <RiskLevel level={level} suffix=" risk" />
        <span className="status-time">
          {loading ? 'Updating…' : `${timeLabel} ${timeOrDate(profile.generated_at)}`}
        </span>
      </div>
      <p className="status-action">{RISK_WORDS[level]}</p>
      <p className="status-headline">{profile.headline}</p>
      <FreshnessNote profile={profile} minutesOld={minutesOld} />

      <div className="status-actions">
        {mostUrgent && mostUrgent.risk_level !== 'LOW' && (
          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={() => onSelectHazard(mostUrgent.hazard)}
          >
            What to do about {hazardMeta(mostUrgent.hazard).short.toLowerCase()}
            <Icon name="arrow_forward" size={16} />
          </button>
        )}
        <SavePlaceButton place={place} savedPlaces={savedPlaces} />
      </div>
    </div>
  );
}

/** Says when the answer is an old copy, or a live one with gaps. */
function FreshnessNote({ profile, minutesOld }) {
  if (profile.source?.kind === 'device') {
    return (
      <p className="status-note">
        This is the last check saved on this device, from {duration(minutesOld)} ago. It will update
        when you are back online.
      </p>
    );
  }
  if (profile.source || minutesOld >= STALE_AFTER_MINUTES) {
    return (
      <p className="status-note">
        Live data is not responding, so this is Tayari&apos;s last good check, from{' '}
        {duration(minutesOld)} ago.
      </p>
    );
  }
  if (profile.partial) {
    return (
      <p className="status-note">
        Some data sources did not respond. Hazards marked &ldquo;last known&rdquo; show the most
        recent check instead.
      </p>
    );
  }
  return null;
}

function SavePlaceButton({ place, savedPlaces }) {
  const { notify } = useToast();
  const saved = savedPlaces.isSaved(place);

  async function toggle() {
    try {
      if (saved) await savedPlaces.remove(place);
      else await savedPlaces.save(place);
    } catch (error) {
      notify({ type: 'error', title: 'Could not update your places', message: error.message });
    }
  }

  return (
    <button type="button" className="btn btn-secondary btn-sm" aria-pressed={saved} onClick={toggle}>
      <Icon name={saved ? 'bookmark_added' : 'bookmark'} size={16} />
      {saved ? 'Saved' : 'Save place'}
    </button>
  );
}
