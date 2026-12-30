import Icon from '@/components/Icon';
import RiskLevel from '@/components/RiskLevel';
import { hazardMeta, isQuietButExposed, onsetLabel } from '@/lib/hazard-meta';

/**
 * One hazard, as a row in the location's list.
 *
 * The design decision that matters here is what leads. Not the score (a number
 * between 0 and 1 tells a reader nothing on its own) but the headline sentence
 * the assessor wrote, which already says what is happening in plain words. The
 * risk level and the onset sit alongside it as qualifiers, because knowing
 * whether you have five minutes or five weeks changes the response as much as
 * knowing how bad it is.
 */
export default function HazardCard({ risk, active, onSelect }) {
  const { label, icon } = hazardMeta(risk.hazard);

  return (
    <button
      type="button"
      className={`hazard-row ${active ? 'is-active' : ''} ${risk.degraded ? 'is-degraded' : ''}`}
      onClick={() => onSelect(risk.hazard)}
      aria-pressed={active}
    >
      <Icon name={icon} size={22} className="hazard-row-icon" />

      <span className="hazard-row-body">
        <span className="hazard-row-name">{label}</span>
        <span className="hazard-row-headline">{risk.headline}</span>
        <span className="hazard-row-meta">
          {onsetLabel(risk.onset)}
          {isQuietButExposed(risk) && ' · exposed area, quiet right now'}
          {risk.degraded && ' · last known, live data unavailable'}
        </span>
      </span>

      <RiskLevel level={risk.risk_level} />
    </button>
  );
}
