import { RISK_COLORS } from '@/lib/constants';
import { formatPercent } from '@/lib/text';

const SIZE = 180;
const CENTER = SIZE / 2;
const RADIUS = 72;
const CIRCUMFERENCE = 2 * Math.PI * RADIUS;

/** The chance of flooding as a ring that fills up. */
export default function RiskGauge({ probability, level }) {
  const color = RISK_COLORS[level];
  const ring = { cx: CENTER, cy: CENTER, r: RADIUS };

  return (
    <div className="risk-gauge">
      <svg className="risk-gauge-svg" viewBox={`0 0 ${SIZE} ${SIZE}`}>
        <circle className="risk-gauge-bg" {...ring} />
        <circle
          className="risk-gauge-fill"
          {...ring}
          stroke={color}
          strokeDasharray={CIRCUMFERENCE}
          strokeDashoffset={CIRCUMFERENCE * (1 - probability)}
        />
      </svg>
      <div className="risk-gauge-center">
        <div className="risk-gauge-value" style={{ color }}>
          {formatPercent(probability)}
        </div>
        <div className="risk-gauge-label">Flood Risk</div>
      </div>
    </div>
  );
}
