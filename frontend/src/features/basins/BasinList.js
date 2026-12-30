import { RiskBadge } from '@/components/RiskLevel';
import { formatPercent } from '@/lib/text';

/** The basins with their current risk, floating over the map. */
export default function BasinList({ basins, loading, error, selected, onSelect }) {
  return (
    <div className="basin-list animate-fade-in">
      {loading && (
        <div className="basin-card basin-card--loading">
          <div className="spinner" />
          Loading basins…
        </div>
      )}
      {error && (
        <div className="notice notice--error" role="alert">
          {error}
        </div>
      )}
      {basins.map((basin) => (
        <BasinCard key={basin.id} basin={basin} active={selected?.id === basin.id} onSelect={onSelect} />
      ))}
    </div>
  );
}

function BasinCard({ basin, active, onSelect }) {
  const level = basin.current_risk?.toLowerCase();
  return (
    <div className={`basin-card ${active ? 'active' : ''}`} onClick={() => onSelect(basin)}>
      <div className={`basin-risk-indicator basin-risk-indicator--${level}`}>
        {formatPercent(basin.flood_probability)}
      </div>
      <div className="basin-info">
        <div className="basin-name">{basin.name}</div>
        <div className="basin-meta">
          <span>{basin.country}</span>
          <span>·</span>
          <span className="basin-discharge">
            {basin.current_discharge != null ? `${basin.current_discharge.toFixed(0)} m³/s` : '—'}
          </span>
        </div>
      </div>
      <RiskBadge level={basin.current_risk} />
    </div>
  );
}
