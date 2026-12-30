import { riskLevelName } from '@/lib/hazard-meta';

/** A risk level as a coloured mark and a word: "Moderate", or "Moderate risk". */
export default function RiskLevel({ level, suffix = '' }) {
  return (
    <span className={`level level--${level.toLowerCase()}`}>
      <span className="level-mark" aria-hidden="true" />
      {riskLevelName(level) + suffix}
    </span>
  );
}

/** The level as the API writes it ("MODERATE"), used on the basin and alert screens. */
export function RiskBadge({ level }) {
  return <span className={`risk-badge risk-badge--${level?.toLowerCase()}`}>{level}</span>;
}
