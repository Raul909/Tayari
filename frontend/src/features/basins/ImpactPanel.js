/** Who and what a flood would reach. */
export default function ImpactPanel({ impact }) {
  const people = impact.estimated_population_at_risk;
  return (
    <>
      <div className="impact-grid">
        <ImpactItem label="Est. people at risk" value={people ? people.toLocaleString() : 'Unknown'} />
        <ImpactItem label="Schools" value={impact.schools_at_risk} />
        <ImpactItem label="Health Facilities" value={impact.clinics_at_risk + impact.hospitals_at_risk} />
        <ImpactItem label="Markets" value={impact.markets_at_risk} />
      </div>

      {impact.flood_zone_km > 0 && (
        <p className="impact-zone">Projected flood zone: {impact.flood_zone_km} km from river</p>
      )}
      <p className="impact-note">
        Estimates from OCHA/IOM displacement data &amp; infrastructure mapping — not a live headcount.
      </p>
    </>
  );
}

function ImpactItem({ label, value }) {
  return (
    <div className="impact-item">
      <div className="impact-value">{value}</div>
      <div className="impact-label">{label}</div>
    </div>
  );
}
