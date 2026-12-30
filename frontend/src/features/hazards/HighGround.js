import { useEffect, useState } from 'react';
import Card from '@/components/Card';
import Icon from '@/components/Icon';
import { fetchHighGround } from '@/features/places/places-api';

/**
 * "Move to higher ground" made concrete: which way, how far, and a route.
 * Shown on the flood and tsunami cards. Nothing is shown when it is unknown.
 */
export default function HighGround({ hazard, place }) {
  const { latitude, longitude } = place;
  const [answer, setAnswer] = useState(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    fetchHighGround({ latitude, longitude }, hazard)
      .then((data) => !cancelled && setAnswer(data))
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
    };
  }, [hazard, latitude, longitude]);

  if (failed) return null;

  return (
    <Card title="Nearest higher ground">
      {!answer && <p className="card-subtitle">Checking the terrain around you…</p>}

      {answer?.already_high && (
        <p className="high-ground-answer">
          This spot is about {answer.elevation_m} m above sea level, above the {answer.needed_m} m that
          tsunami guidance asks for. If a warning is issued, stay away from the shore.
        </p>
      )}

      {answer?.target && <Route target={answer.target} />}
      {answer && <p className="high-ground-note">{answer.note}</p>}
    </Card>
  );
}

function Route({ target }) {
  return (
    <>
      <p className="high-ground-answer">
        <strong>
          {target.distance_km} km {target.direction}
        </strong>
        , about {target.gain_m} m higher ({target.elevation_m} m above sea level).
      </p>
      <div className="high-ground-actions">
        <a className="btn btn-primary btn-sm" href={target.directions_url} target="_blank" rel="noopener noreferrer">
          <Icon name="directions_walk" size={18} />
          Walking directions
        </a>
        <a className="link-button" href={target.osm_url} target="_blank" rel="noopener noreferrer">
          Open in OpenStreetMap
        </a>
      </div>
    </>
  );
}
