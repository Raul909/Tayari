'use client';

import { useEffect, useState } from 'react';
import Icon from '@/components/Icon';
import { apiFetch } from '@/lib/http';

/**
 * "Move to higher ground" made concrete: which way, how far, and a route.
 * Shown on the flood and tsunami cards (GET /api/places/high-ground).
 */
export default function HighGround({ hazard, location }) {
  const [state, setState] = useState({ status: 'loading' });

  useEffect(() => {
    let cancelled = false;
    const params = new URLSearchParams({
      lat: Number(location.latitude).toFixed(4),
      lon: Number(location.longitude).toFixed(4),
      hazard,
    });
    apiFetch(`/api/places/high-ground?${params}`)
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
      .then((data) => !cancelled && setState({ status: 'ready', data }))
      .catch(() => !cancelled && setState({ status: 'error' }));
    return () => {
      cancelled = true;
    };
  }, [hazard, location.latitude, location.longitude]);

  if (state.status === 'error') return null;

  const data = state.data;
  const target = data?.target;

  return (
    <div className="card high-ground">
      <div className="card-header">
        <div className="card-title">Nearest higher ground</div>
      </div>
      {state.status === 'loading' && <p className="card-subtitle">Checking the terrain around you…</p>}

      {data && data.already_high && (
        <p className="high-ground-answer">
          This spot is about {data.elevation_m} m above sea level, above the {data.needed_m} m that
          tsunami guidance asks for. If a warning is issued, stay away from the shore.
        </p>
      )}

      {target && (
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
      )}

      {data && <p className="high-ground-note">{data.note}</p>}
    </div>
  );
}
