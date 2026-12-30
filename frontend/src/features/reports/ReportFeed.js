import { useState } from 'react';
import { CardHeader } from '@/components/Card';
import Loading from '@/components/Loading';
import { BASINS } from '@/lib/constants';
import ReportCard from './ReportCard';

const ALL = 'all';
const MAX_SHOWN = 20;

/** The latest reports, everywhere or around one basin. */
export default function ReportFeed({ reports, loading, onUpdated }) {
  const [area, setArea] = useState(ALL);
  // The API lists them oldest first.
  const shown = reports
    .filter((report) => area === ALL || report.basin_id === area)
    .slice(-MAX_SHOWN)
    .reverse();

  return (
    <div className="card">
      <CardHeader title="Recent reports" aside={<AreaFilter value={area} onChange={setArea} />} />
      {loading && <Loading />}
      {!loading && !shown.length && (
        <div className="empty-state">No reports here yet. Be the first to report.</div>
      )}
      <div className="report-list">
        {shown.map((report) => (
          <ReportCard key={report.id} report={report} onUpdated={onUpdated} />
        ))}
      </div>
    </div>
  );
}

function AreaFilter({ value, onChange }) {
  return (
    <select
      className="form-select report-feed-filter"
      value={value}
      onChange={(event) => onChange(event.target.value)}
      aria-label="Filter reports by area"
    >
      <option value={ALL}>All areas</option>
      {Object.values(BASINS).map((basin) => (
        <option key={basin.id} value={basin.id}>
          {basin.name}
        </option>
      ))}
    </select>
  );
}
