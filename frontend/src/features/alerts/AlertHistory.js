import Card from '@/components/Card';
import { RiskBadge } from '@/components/RiskLevel';
import { hazardMeta } from '@/lib/hazard-meta';

/**
 * What an alert was about. The API keeps both kinds in one field: a basin
 * ("shabelle") or a hazard and a place ("extreme_heat@-33.87,151.21").
 */
function subjectLabel(subject) {
  if (!subject) return '—';
  const [hazard, coordinates] = subject.split('@');
  return coordinates ? `${hazardMeta(hazard).short} · ${coordinates}` : subject;
}

/** Every alert sent, newest first. */
export default function AlertHistory({ alerts }) {
  return (
    <Card
      title="Alert history"
      aside={<span className="card-subtitle">{alerts.length} sent</span>}
      className="alert-history"
    >
      {alerts.length === 0 ? (
        <div className="empty-state">No alerts sent yet.</div>
      ) : (
        <div className="table-container">
          <table>
            <thead>
              <tr>
                <th>Subject</th>
                <th>Risk</th>
                <th>Audience</th>
                <th>Language</th>
                <th>Recipients</th>
                <th>Sent at</th>
              </tr>
            </thead>
            <tbody>
              {[...alerts].reverse().map((alert) => (
                <tr key={alert.id}>
                  <td>{subjectLabel(alert.basin_id)}</td>
                  <td>
                    <RiskBadge level={alert.risk_level} />
                  </td>
                  <td>{alert.role}</td>
                  <td>{alert.language}</td>
                  <td>{alert.recipients_count}</td>
                  <td>{new Date(alert.sent_at).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}
