/**
 * Words and labels for hazards and risk levels, with no dependencies.
 *
 * Shared by the web app and the edge functions that serve the lite pages
 * (edge/lite), which run outside the browser and outside Next.js. Keeping
 * these in one plain module means a hazard is called the same thing on the
 * full site, on a basic phone and in every advisory link.
 */

const HAZARD_META = {
  flood: { label: 'River flooding', short: 'Flood', icon: 'flood' },
  earthquake: { label: 'Earthquake', short: 'Quake', icon: 'earthquake' },
  tsunami: { label: 'Tsunami', short: 'Tsunami', icon: 'tsunami' },
  volcano: { label: 'Volcanic activity', short: 'Volcano', icon: 'volcano' },
  cyclone: { label: 'Cyclone & severe storm', short: 'Storm', icon: 'cyclone' },
  extreme_heat: { label: 'Extreme heat', short: 'Heat', icon: 'thermostat' },
  wildfire: { label: 'Wildfire weather', short: 'Wildfire', icon: 'local_fire_department' },
  drought: { label: 'Drought', short: 'Drought', icon: 'wb_sunny' },
  landslide: { label: 'Landslide', short: 'Landslide', icon: 'landslide' },
};

export const HAZARD_COUNT = Object.keys(HAZARD_META).length;

export function hazardMeta(hazard) {
  return HAZARD_META[hazard] || { label: hazard, short: hazard, icon: 'warning' };
}

// How fast a hazard arrives, in words the reader can act on.
const ONSET_LABELS = {
  instant: 'No warning possible',
  minutes: 'Minutes',
  hours: 'Hours',
  days: 'Days',
  seasons: 'Weeks to months',
};

export function onsetLabel(onset) {
  return ONSET_LABELS[onset] || onset;
}

/** Risk levels, from least to most serious. */
const RISK_LEVELS = ['LOW', 'MODERATE', 'HIGH', 'EXTREME'];

export function isHigherRisk(level, than) {
  return RISK_LEVELS.indexOf(level) > RISK_LEVELS.indexOf(than);
}

/** "Moderate" for MODERATE. */
export function riskLevelName(level) {
  const word = String(level);
  return word.charAt(0) + word.slice(1).toLowerCase();
}

/** Exposed to something that is not happening now, which can read as "nothing to worry about". */
export function isQuietButExposed(risk) {
  return risk.risk_level === 'LOW' && risk.susceptibility >= 0.5;
}

/** The overall level as an answer rather than a label. */
export const RISK_WORDS = {
  LOW: 'All clear for now',
  MODERATE: 'Stay alert',
  HIGH: 'Take action',
  EXTREME: 'Act now — danger',
};

// One-tap starting points for someone who just wants to see what this does,
// spread across the hazards and the regions Tayari was built for.
export const EXAMPLE_PLACES = [
  { name: 'Beledweyne', country: 'Somalia', country_code: 'so', latitude: 4.74, longitude: 45.2 },
  { name: 'Nairobi', country: 'Kenya', country_code: 'ke', latitude: -1.2864, longitude: 36.8172 },
  { name: 'Jakarta', country: 'Indonesia', country_code: 'id', latitude: -6.2088, longitude: 106.8456 },
  { name: 'Manila', country: 'Philippines', country_code: 'ph', latitude: 14.5995, longitude: 120.9842 },
  { name: 'Naples', country: 'Italy', country_code: 'it', latitude: 40.8518, longitude: 14.2681 },
];
