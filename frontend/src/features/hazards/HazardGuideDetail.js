import Link from 'next/link';
import Card from '@/components/Card';
import Icon from '@/components/Icon';
import { BASINS } from '@/lib/constants';
import { hazardMeta, onsetLabel } from '@/lib/hazard-meta';
import SourceList from './SourceList';

/** One hazard explained: warning time, what is happening now, and where its numbers come from. */
export default function HazardGuideDetail({ hazard, events }) {
  return (
    <div className="hazard-guide-detail">
      <Card
        title={
          <span className="hazard-guide-title">
            <Icon name={hazardMeta(hazard.hazard).icon} size={20} />
            {hazard.label}
          </span>
        }
      >
        <p className="hazard-guide-desc">{hazard.description}</p>
        <dl className="hazard-facts">
          <Fact name="Warning time">{hazard.lead_time}</Fact>
          <Fact name="How fast it arrives">{onsetLabel(hazard.onset)}</Fact>
          <Fact name="Can it be forecast?">
            {hazard.forecastable
              ? 'Yes — this card is a forecast'
              : 'No — this card is about readiness and what has already happened'}
          </Fact>
        </dl>
        <LiveCount hazard={hazard.hazard} events={events} />

        <div className="hazard-guide-actions">
          <Link href="/" className="btn btn-primary">
            Check this at my location
          </Link>
          <Link href={`/alerts?hazard=${hazard.hazard}`} className="btn">
            Set up an alert
          </Link>
        </div>
      </Card>

      {hazard.hazard === 'flood' && <CalibratedRivers />}

      <Card title="Where the numbers come from">
        <SourceList sources={hazard.data_sources} />
      </Card>
    </div>
  );
}

function Fact({ name, children }) {
  return (
    <div>
      <dt>{name}</dt>
      <dd>{children}</dd>
    </div>
  );
}

// Only the two hazards where "happening right now somewhere on Earth" means
// something. A heatwave is local; there is no honest worldwide count of one.
const LIVE_COUNTS = {
  earthquake: {
    feed: 'earthquakes',
    text: 'earthquakes of magnitude 4.5 or above worldwide in the last 7 days',
  },
  volcano: { feed: 'volcanoes', text: 'volcanoes currently erupting worldwide' },
};

function LiveCount({ hazard, events }) {
  const live = LIVE_COUNTS[hazard];
  if (!live || !events) return null;

  if (events.unavailable?.includes(live.feed)) {
    return (
      <p className="hazard-live hazard-live--degraded">
        The live feed could not be reached, so no count is shown rather than a zero that would read
        as &ldquo;nothing is happening&rdquo;.
      </p>
    );
  }
  return (
    <p className="hazard-live">
      <strong>{events[live.feed].length}</strong> {live.text}
    </p>
  );
}

/** The eight basins with their own dashboard: a detail of the flood hazard. */
function CalibratedRivers() {
  return (
    <Card title="Eight individually calibrated rivers">
      <p className="hazard-guide-desc">
        Anywhere else, Tayari estimates the flood threshold from the river&apos;s own five-year
        record. On these eight it is calibrated against documented historical floods and scored for
        skill, which makes them the more reliable answer.
      </p>
      <ul className="basin-mini-list">
        {Object.values(BASINS).map((basin) => (
          <li key={basin.id}>
            <span className="basin-mini-name">{basin.name}</span>
            <span className="basin-mini-meta">
              {basin.river} · {basin.country}
            </span>
          </li>
        ))}
      </ul>
      <Link href="/basins" className="btn">
        Open the basin dashboard
      </Link>
    </Card>
  );
}
