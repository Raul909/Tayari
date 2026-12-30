'use client';

import { useEffect, useRef, useState } from 'react';
import Icon from '@/components/Icon';
import Loading from '@/components/Loading';
import PageHeader from '@/components/PageHeader';
import { hazardMeta, onsetLabel } from '@/lib/hazard-meta';
import { isPhoneScreen } from '@/lib/screen';
import HazardGuideDetail from './HazardGuideDetail';
import { fetchHazardTypes } from './hazards-api';
import { useLiveEvents } from './useLiveEvents';

/**
 * What Tayari watches, how much warning each hazard gives, and what is happening
 * now. /hazards?h=volcano opens on that hazard.
 */
export default function HazardGuide() {
  const { hazards, selected, setSelected, loading, error } = useHazardTypes();
  const events = useLiveEvents();

  return (
    <div className="page-container">
      <PageHeader title="Hazards">
        The nine hazards Tayari watches, what warning each one gives you, and where its numbers come
        from. Pick one to see what is happening now and to set up an alert.
      </PageHeader>

      {error && (
        <div className="notice notice--error" role="alert">
          {error}
        </div>
      )}

      {loading ? (
        <Loading />
      ) : (
        <div className="hazard-guide">
          <div className="hazard-grid">
            {hazards.map((hazard) => (
              <HazardTile
                key={hazard.hazard}
                hazard={hazard}
                active={hazard === selected}
                onClick={() => setSelected(hazard === selected ? null : hazard)}
              />
            ))}
          </div>

          {selected ? (
            <ScrolledIntoView key={selected.hazard}>
              <HazardGuideDetail hazard={selected} events={events} />
            </ScrolledIntoView>
          ) : (
            <div className="card hazard-guide-empty">
              <p>
                Select a hazard above to read what it is, how much warning it gives, where the data
                comes from, and to send an advisory to a phone.
              </p>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function HazardTile({ hazard, active, onClick }) {
  return (
    <button
      type="button"
      className={`hazard-tile ${active ? 'active' : ''}`}
      onClick={onClick}
      aria-pressed={active}
    >
      <span className="hazard-tile-icon">
        <Icon name={hazardMeta(hazard.hazard).icon} size={24} />
      </span>
      <span className="hazard-tile-label">{hazard.label}</span>
      <span className="hazard-tile-onset">
        {hazard.forecastable ? onsetLabel(hazard.onset) : 'No forecast possible'}
      </span>
    </button>
  );
}

/** On a phone the detail opens below nine tiles, out of sight, so a tap would seem to do nothing. */
function ScrolledIntoView({ children }) {
  const container = useRef(null);

  useEffect(() => {
    if (isPhoneScreen()) container.current.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }, []);

  return (
    <div ref={container} className="hazard-guide-target">
      {children}
    </div>
  );
}

function useHazardTypes() {
  const [hazards, setHazards] = useState([]);
  const [selected, setSelected] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetchHazardTypes()
      .then((types) => {
        const linked = new URLSearchParams(window.location.search).get('h');
        setHazards(types);
        setSelected(types.find((type) => type.hazard === linked) || null);
      })
      .catch(() => setError('Could not load the hazard list. Please try again in a moment.'))
      .finally(() => setLoading(false));
  }, []);

  return { hazards, selected, setSelected, loading, error };
}
