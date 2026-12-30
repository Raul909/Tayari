import HazardCard from '@/features/hazards/HazardCard';
import { HAZARD_COUNT, hazardMeta } from '@/lib/hazard-meta';

/** The hazards that apply at a place, most urgent first, and the ones that do not. */
export default function HazardList({ profile, selected, onSelect }) {
  const { hazards, screened_out: screenedOut } = profile;

  return (
    <>
      <div className="hazard-list-head">
        <h2 className="section-title">Hazards checked here</h2>
        <span className="section-meta">
          {hazards.length} of {HAZARD_COUNT} apply
        </span>
      </div>
      <ul className="hazard-list">
        {hazards.map((risk) => (
          <li key={risk.hazard}>
            <HazardCard risk={risk} active={selected === risk.hazard} onSelect={onSelect} />
          </li>
        ))}
      </ul>

      {screenedOut.length > 0 && (
        <p className="hazard-screened">
          Not relevant here: {screenedOut.map((hazard) => hazardMeta(hazard).short).join(', ')}.
          There is no physical basis for these at this location.
        </p>
      )}
    </>
  );
}
