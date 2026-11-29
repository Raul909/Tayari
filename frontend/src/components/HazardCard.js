'use client';

import Icon from '@/components/Icon';
import { hazardMeta, ONSET_LABELS } from '@/lib/hazards';

/**
 * One hazard, as a row in the location's list.
 *
 * The design decision that matters here is what leads. Not the score — a number
 * between 0 and 1 tells a reader nothing on its own — but the headline sentence
 * the assessor wrote, which already says what is happening in plain words. The
 * risk badge and the onset sit alongside it as qualifiers, because knowing
 * whether you have five minutes or five weeks changes the response as much as
 * knowing how bad it is.
 */
export default function HazardCard({ risk, active, onSelect }) {
  const meta = hazardMeta(risk.hazard);
  const level = risk.risk_level.toLowerCase();

  return (
    <button
      type="button"
      className={`hazard-row ${active ? 'is-active' : ''} ${risk.degraded ? 'is-degraded' : ''}`}
      onClick={() => onSelect(risk)}
      aria-pressed={active}
    >
      <Icon name={meta.icon} size={22} className="hazard-row-icon" />

      <span className="hazard-row-body">
        <span className="hazard-row-name">{meta.label}</span>
        <span className="hazard-row-headline">{risk.headline}</span>
        <span className="hazard-row-meta">
          {ONSET_LABELS[risk.onset] || risk.onset}
          {/* Susceptibility only earns space when it is the more interesting
              number — a place badly exposed to something that is not happening
              right now, which is exactly what reads as "nothing to worry about". */}
          {risk.risk_level === 'LOW' && risk.susceptibility >= 0.5 && ' · exposed area, quiet right now'}
          {risk.degraded && ' · last known, live data unavailable'}
        </span>
      </span>

      <span className={`level level--${level}`}>
        <span className="level-mark" aria-hidden="true" />
        {risk.risk_level.charAt(0) + risk.risk_level.slice(1).toLowerCase()}
      </span>
    </button>
  );
}
