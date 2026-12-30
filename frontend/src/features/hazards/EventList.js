import Card from '@/components/Card';
import Icon from '@/components/Icon';
import { isRecent, shortDateTime, timeAgo } from '@/lib/time';

const occurredAt = (event) => Date.parse(event.occurred_at || 0);

/** What has already happened near the place, newest first. */
export default function EventList({ events, icon }) {
  const newestFirst = [...events].sort((a, b) => occurredAt(b) - occurredAt(a));

  return (
    <Card title="Recent events" aside={<span className="card-subtitle">Newest first</span>}>
      <ul className="event-list">
        {newestFirst.map((event) => (
          <EventItem key={event.id} event={event} icon={icon} />
        ))}
      </ul>
    </Card>
  );
}

function EventItem({ event, icon }) {
  const magnitude = event.magnitude?.toFixed(1);
  const title = event.detail || event.title;

  return (
    <li className={`event-item ${isRecent(event.occurred_at) ? 'is-recent' : ''}`}>
      <span className="event-mag" aria-label={magnitude && `Magnitude ${magnitude}`}>
        {magnitude ? `M${magnitude}` : <Icon name={icon} size={16} />}
      </span>
      <span className="event-body">
        <span className="event-title">
          {event.url ? (
            <a href={event.url} target="_blank" rel="noopener noreferrer">
              {title}
            </a>
          ) : (
            title
          )}
        </span>
        <span className="event-meta">
          {event.occurred_at && (
            <time dateTime={event.occurred_at} title={shortDateTime(event.occurred_at)}>
              {timeAgo(event.occurred_at)}
            </time>
          )}
          {event.distance_km != null && <span>{event.distance_km.toFixed(0)} km away</span>}
          {event.depth_km != null && <span>{event.depth_km.toFixed(0)} km deep</span>}
        </span>
      </span>
    </li>
  );
}
