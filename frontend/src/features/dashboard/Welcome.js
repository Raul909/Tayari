import Icon from '@/components/Icon';
import { EXAMPLE_PLACES } from '@/lib/hazard-meta';

/** What Tayari is, and somewhere to start, for a visitor who has not chosen a place. */
export default function Welcome({ onSelect }) {
  return (
    <div className="hazard-empty">
      <h1 className="hazard-empty-title">What could affect where you are?</h1>
      <p className="hazard-empty-text">
        Tayari checks floods, earthquakes, tsunami, volcanoes, storms, heat, wildfire, drought and
        landslides against live data for any place on Earth, and tells you what to do about the ones
        that matter. No account needed.
      </p>
      <p className="hazard-empty-hint">Search above, use your location, or start with one of these:</p>
      <ul className="example-places">
        {EXAMPLE_PLACES.map((place) => (
          <li key={place.name}>
            <button type="button" className="text-button" onClick={() => onSelect(place)}>
              {place.name}, {place.country}
              <Icon name="arrow_forward" size={16} />
            </button>
          </li>
        ))}
      </ul>
      <p className="hazard-empty-lite">
        Slow connection or an older phone? <a href="/lite">Use the text-only version</a>.
      </p>
    </div>
  );
}
