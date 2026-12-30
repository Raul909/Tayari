import dynamic from 'next/dynamic';
import Card from '@/components/Card';
import { SelectField } from '@/components/fields';
import Icon from '@/components/Icon';
import LanguageButtons from '@/components/LanguageButtons';
import Loading from '@/components/Loading';
import { RiskBadge } from '@/components/RiskLevel';
import { ROLES } from '@/lib/constants';
import { plural } from '@/lib/text';
import BasinAdvisory from './BasinAdvisory';
import ImpactPanel from './ImpactPanel';
import RiskGauge from './RiskGauge';

// chart.js (~150 KB) is only needed once a basin is opened, so it is not part of
// what the page loads first.
const ForecastChart = dynamic(() => import('./ForecastChart'), { ssr: false, loading: () => <Loading /> });

/** Everything about one basin: risk, river level, impact and what to do. */
export default function BasinPanel({
  basin,
  forecast,
  loading,
  role,
  onRoleChange,
  language,
  onLanguageChange,
  onClose,
}) {
  return (
    <div className="side-panel">
      <button type="button" className="mobile-back-btn" onClick={onClose}>
        <Icon name="arrow_back" size={18} /> Back to map
      </button>

      {loading && !forecast && <Loading label="Loading forecast…" />}

      {forecast && (
        <>
          <div>
            <h2 className="basin-panel-title">{forecast.basin.name}</h2>
            <div className="basin-panel-river">
              {forecast.basin.river} · {forecast.basin.country}
            </div>
          </div>

          <FloodRiskCard risk={forecast.risk} />

          <Card
            title="River discharge"
            aside={
              <span className="card-subtitle">{forecast.basin.current_discharge?.toFixed(1)} m³/s</span>
            }
          >
            <ForecastChart discharge={forecast.discharge} />
          </Card>

          <Card title="Impact assessment">
            <ImpactPanel impact={forecast.impact} />
          </Card>

          <Card title="Advisory" aside={loading && <span className="card-subtitle">Updating…</span>}>
            <div className="advisory-controls">
              <SelectField
                id="role-select"
                label="Audience"
                options={ROLES}
                value={role}
                onChange={onRoleChange}
              />
              <LanguageButtons languages={basin.languages} value={language} onChange={onLanguageChange} />
            </div>
            {forecast.advisory && (
              <BasinAdvisory
                advisory={forecast.advisory}
                basinId={basin.id}
                role={role}
                language={language}
              />
            )}
          </Card>
        </>
      )}
    </div>
  );
}

function FloodRiskCard({ risk }) {
  const days = risk.threshold_exceedance_days;
  return (
    <Card title="Flood risk" aside={<RiskBadge level={risk.risk_level} />}>
      <RiskGauge probability={risk.probability} level={risk.risk_level} />
      <p className="basin-panel-outlook">
        {days != null
          ? `Flood threshold may be crossed in ${plural(days, 'day')}`
          : 'No threshold exceedance expected in 7 days'}
      </p>
    </Card>
  );
}
