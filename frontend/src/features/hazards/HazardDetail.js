import Card from '@/components/Card';
import Icon from '@/components/Icon';
import RiskLevel from '@/components/RiskLevel';
import { hazardMeta, onsetLabel } from '@/lib/hazard-meta';
import EventList from './EventList';
import HazardAdvice from './HazardAdvice';
import HighGround from './HighGround';
import IndicatorList from './IndicatorList';
import SourceList from './SourceList';

/** Hazards where the thing to do is climb. */
const HIGH_GROUND_HAZARDS = ['flood', 'tsunami'];

/**
 * The expanded view of one hazard: what is happening, what to do about it, and
 * the measurements, events and sources behind that.
 */
export default function HazardDetail({ risk, place, languages, onClose }) {
  const { label, icon } = hazardMeta(risk.hazard);

  return (
    <div className="hazard-detail">
      <button type="button" className="mobile-back-btn" onClick={onClose}>
        <Icon name="arrow_back" size={18} /> Back to all hazards
      </button>

      <header className="hazard-detail-head">
        <span className="hazard-detail-icon">
          <Icon name={icon} size={28} />
        </span>
        <div>
          <h2 className="hazard-detail-title">{label}</h2>
          <div className="hazard-detail-sub">
            <RiskLevel level={risk.risk_level} suffix=" risk" />
            <span className="hazard-detail-onset">{onsetLabel(risk.onset)}</span>
          </div>
        </div>
      </header>

      <Card>
        <p className="hazard-detail-headline">{risk.headline}</p>
        {risk.summary && <p className="hazard-detail-summary">{risk.summary}</p>}

        {/* Warning time is stated on every card, including the ones where the
            honest answer is that there isn't any. A reader who assumes an
            earthquake card works like a forecast has been misled by omission. */}
        {risk.lead_time && (
          <p className="hazard-detail-lead">
            <span className="hazard-detail-lead-label">Warning time</span>
            {risk.lead_time}
          </p>
        )}
      </Card>

      <HazardAdvice risk={risk} place={place} languages={languages} />

      {risk.indicators.length > 0 && <IndicatorList indicators={risk.indicators} />}
      {HIGH_GROUND_HAZARDS.includes(risk.hazard) && <HighGround hazard={risk.hazard} place={place} />}
      {risk.events.length > 0 && <EventList events={risk.events} icon={icon} />}

      <Card title="Where this comes from">
        <SourceList sources={risk.data_sources} />
        {risk.note && <p className="source-note">{risk.note}</p>}
        <p className="source-confidence">
          Confidence in this assessment: {Math.round(risk.confidence * 100)}%
        </p>
      </Card>
    </div>
  );
}
