import { useCallback, useEffect, useRef, useState } from 'react';
import Icon from '@/components/Icon';
import { useOutsideClick } from '@/hooks/useOutsideClick';
import { placeLabel } from '@/lib/place';
import { detectLocation } from './device-location';
import { searchPlaces } from './places-api';

const MIN_QUERY_LENGTH = 2;
const TYPING_PAUSE_MS = 300;

/**
 * Choosing a place: device location, or a name.
 *
 * Both paths are offered equally rather than leading with a permission prompt.
 * Geolocation is refused or unavailable often enough (blocked by policy, an
 * older device, a shared computer, someone checking on a relative's town rather
 * than their own) that treating search as the fallback would leave a lot of
 * people at a dead end.
 */
export default function LocationBar({ location, onSelect, busy = false, currentLabel = 'Showing' }) {
  const [detecting, setDetecting] = useState(false);
  const [error, setError] = useState(null);

  function select(place) {
    setError(null);
    onSelect(place);
  }

  async function locate() {
    setDetecting(true);
    setError(null);
    try {
      select(await detectLocation());
    } catch (failure) {
      setError(failure.message);
    } finally {
      setDetecting(false);
    }
  }

  return (
    <div className="location-bar">
      <div className="location-bar-row">
        <PlaceSearch onSelect={select} />
        <button
          type="button"
          className={`btn ${location ? 'btn-ghost' : 'btn-primary'} location-detect`}
          onClick={locate}
          disabled={detecting || busy}
        >
          {detecting ? (
            'Locating…'
          ) : (
            <>
              <Icon name="my_location" size={18} /> Use my location
            </>
          )}
        </button>
      </div>

      {location && (
        <div className="location-current">
          <span className="location-current-label">{currentLabel}</span>
          <strong>{placeLabel(location)}</strong>
          {busy && <span className="location-current-busy">Assessing hazards…</span>}
        </div>
      )}

      {error && (
        <div className="notice notice--error location-error" role="alert">
          {error}
        </div>
      )}
    </div>
  );
}

/** The search box, with the places that match below it. */
function PlaceSearch({ onSelect }) {
  const [query, setQuery] = useState('');
  const [open, setOpen] = useState(false);
  const { results, searching } = usePlaceSearch(query);
  const container = useRef(null);

  const close = useCallback(() => setOpen(false), []);
  useOutsideClick(container, close, open);

  function pick(place) {
    onSelect(place);
    setQuery('');
    close();
  }

  function onKeyDown(event) {
    if (event.key === 'Escape') close();
    // Enter takes the top match: the obvious intent when someone types a name
    // and presses return, rather than a dead keypress.
    if (event.key === 'Enter' && results.length) {
      event.preventDefault();
      pick(results[0]);
    }
  }

  return (
    <div className="location-search" ref={container}>
      <input
        type="search"
        className="form-input location-search-input"
        placeholder="Search a town or city…"
        value={query}
        onChange={(event) => {
          setQuery(event.target.value);
          setOpen(true);
        }}
        onKeyDown={onKeyDown}
        onFocus={() => setOpen(true)}
        aria-label="Search for a place"
        autoComplete="off"
      />
      {searching && <span className="location-search-spinner" aria-hidden="true" />}

      {open && results.length > 0 && (
        <ul className="location-results">
          {results.map((place) => (
            <li key={`${place.latitude},${place.longitude},${place.name}`}>
              <button type="button" onClick={() => pick(place)}>
                <span className="location-result-name">{place.name}</span>
                <span className="location-result-meta">
                  {[place.admin1, place.country].filter(Boolean).join(', ')}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

/** The places matching what has been typed so far. */
function usePlaceSearch(query) {
  // The answer keeps the text it is for, which is how we know a newer one is on its way.
  const [answer, setAnswer] = useState({ query: '', results: [] });
  const wanted = query.trim();
  const longEnough = wanted.length >= MIN_QUERY_LENGTH;

  useEffect(() => {
    if (!longEnough) return undefined;
    let cancelled = false;
    // Wait for a pause in typing: the geocoder is a shared free service, and a
    // request per keystroke is slow for the reader and rude to the upstream.
    const timer = setTimeout(async () => {
      const results = await searchPlaces(wanted).catch(() => []);
      if (!cancelled) setAnswer({ query: wanted, results });
    }, TYPING_PAUSE_MS);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [wanted, longEnough]);

  return {
    results: longEnough ? answer.results : [],
    searching: longEnough && answer.query !== wanted,
  };
}
