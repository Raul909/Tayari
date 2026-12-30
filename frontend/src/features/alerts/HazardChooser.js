import Icon from '@/components/Icon';
import { hazardMeta } from '@/lib/hazard-meta';

export default function HazardChooser({ hazards, value, onChange }) {
  return (
    <div className="hazard-chooser">
      {hazards.map((hazard) => {
        const { icon, short } = hazardMeta(hazard);
        return (
          <button
            key={hazard}
            type="button"
            className={`hazard-chip ${value === hazard ? 'active' : ''}`}
            onClick={() => onChange(hazard)}
            aria-pressed={value === hazard}
          >
            <Icon name={icon} size={18} /> {short}
          </button>
        );
      })}
    </div>
  );
}
