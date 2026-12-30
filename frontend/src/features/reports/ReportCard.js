import { useState } from 'react';
import Icon from '@/components/Icon';
import { BASINS, reportStatus } from '@/lib/constants';
import { assetUrl } from '@/lib/http';
import AdviceForm from './AdviceForm';

const formatTime = (value) => new Date(value).toLocaleString();

/** One report, with the advice people have given on it. */
export default function ReportCard({ report, onUpdated }) {
  const [advising, setAdvising] = useState(false);
  const status = reportStatus(report.status);
  const photo = assetUrl(report.photo_url);
  const advice = report.advice || [];

  return (
    <article className="report-card" style={{ '--status-color': status.color }}>
      <div className="report-card-head">
        <strong>{status.label}</strong>
        <time dateTime={report.submitted_at}>{formatTime(report.submitted_at)}</time>
      </div>
      <div className="report-card-meta">{BASINS[report.basin_id]?.name || report.basin_id}</div>

      {photo && (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={photo} alt={`Report #${report.id} conditions`} loading="lazy" className="report-card-photo" />
      )}
      {report.description && <p className="report-card-text">{report.description}</p>}
      <div className="report-card-meta">
        {report.latitude.toFixed(4)}, {report.longitude.toFixed(4)}
        {report.reporter_name && ` · by ${report.reporter_name}`}
      </div>

      {advice.length > 0 && <AdviceList advice={advice} />}

      {advising ? (
        <AdviceForm reportId={report.id} onSent={onUpdated} onClose={() => setAdvising(false)} />
      ) : (
        <button type="button" className="btn btn-ghost btn-sm" onClick={() => setAdvising(true)}>
          <Icon name="chat_bubble" size={16} />
          Give advice{advice.length > 0 && ` (${advice.length})`}
        </button>
      )}
    </article>
  );
}

function AdviceList({ advice }) {
  return (
    <ul className="report-advice">
      {advice.map((item) => (
        <li key={item.id}>
          {item.message}
          <div className="report-advice-meta">
            {item.author_name || 'Responder'} · {formatTime(item.created_at)}
          </div>
        </li>
      ))}
    </ul>
  );
}
