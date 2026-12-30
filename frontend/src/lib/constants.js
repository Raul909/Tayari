/**
 * Constants for the Tayari app.
 */

export const BASINS = {
  shabelle: {
    id: 'shabelle',
    name: 'Shabelle Basin (Beledweyne)',
    river: 'Shabelle River',
    country: 'Somalia',
    lat: 4.74,
    lng: 45.20,
  },
  juba: {
    id: 'juba',
    name: 'Juba Basin (Luuq)',
    river: 'Juba River',
    country: 'Somalia',
    lat: 3.80,
    lng: 42.54,
  },
  tana: {
    id: 'tana',
    name: 'Tana Basin (Garsen)',
    river: 'Tana River',
    country: 'Kenya',
    lat: -2.27,
    lng: 40.12,
  },
  nzoia: {
    id: 'nzoia',
    name: 'Nzoia Basin (Budalangi)',
    river: 'Nzoia River',
    country: 'Kenya',
    lat: 0.10,
    lng: 34.05,
  },
  awash: {
    id: 'awash',
    name: 'Awash Basin (Dubti)',
    river: 'Awash River',
    country: 'Ethiopia',
    lat: 11.73,
    lng: 41.08,
  },
  white_nile: {
    id: 'white_nile',
    name: 'White Nile Basin (Bor)',
    river: 'White Nile',
    country: 'South Sudan',
    lat: 6.21,
    lng: 31.56,
  },
  blue_nile: {
    id: 'blue_nile',
    name: 'Blue Nile Basin (Khartoum)',
    river: 'Blue Nile',
    country: 'Sudan',
    lat: 15.55,
    lng: 32.53,
  },
  omo: {
    id: 'omo',
    name: 'Omo Basin (Omorate)',
    river: 'Omo River',
    country: 'Ethiopia',
    lat: 4.80,
    lng: 35.96,
  },
};

// A light "positron" basemap keeps the risk markers legible and the tiles cheap
// to download.
export const MAP_STYLE_URL = 'https://tiles.openfreemap.org/styles/positron';

// The warning scale. Functional colour only: it follows the yellow-orange-red
// convention national weather warnings use, so it reads without a legend.
export const RISK_COLORS = {
  LOW: '#4F7A57',
  MODERATE: '#C99700',
  HIGH: '#D4570F',
  EXTREME: '#B0182A',
};

// Who the advice is written for. What a person's day contains decides what
// they can do about a hazard: a fisher secures a boat, a driver avoids a road,
// a carer moves the people who cannot move themselves. Values match the
// backend's UserRole; `county_officer` keeps its old value for saved settings.
export const ROLES = [
  { value: 'general', label: 'General Public' },
  { value: 'farmer', label: 'Farmer' },
  { value: 'pastoralist', label: 'Herder / Pastoralist' },
  { value: 'fisher', label: 'Fisher / Boat Operator' },
  { value: 'outdoor_worker', label: 'Outdoor / Construction Worker' },
  { value: 'driver', label: 'Driver / Transport' },
  { value: 'trader', label: 'Shopkeeper / Trader' },
  { value: 'health_worker', label: 'Health Worker' },
  { value: 'teacher', label: 'Teacher' },
  { value: 'student', label: 'Student / Youth' },
  { value: 'caregiver', label: 'Parent / Carer' },
  { value: 'traveller', label: 'Visitor / Traveller' },
  { value: 'community_leader', label: 'Community Leader' },
  { value: 'county_officer', label: 'Local Official' },
];

// Every language Tayari writes advice in, by its English name (for sentences
// such as "shown in Swahili instead"). Which ones a place offers comes from
// the API (`languages` on the profile and the basin), so a reader in Peru is
// never handed a Somali button. Codes match the backend's Language enum.
export const LANGUAGE_LABELS = {
  en: 'English',
  so: 'Somali',
  sw: 'Swahili',
  ar: 'Arabic',
  hi: 'Hindi',
  bn: 'Bengali',
  ur: 'Urdu',
  ne: 'Nepali',
  ta: 'Tamil',
  zh: 'Chinese',
  ja: 'Japanese',
  id: 'Indonesian',
  fil: 'Filipino',
  vi: 'Vietnamese',
  th: 'Thai',
  tr: 'Turkish',
  fa: 'Persian',
  ps: 'Pashto',
  es: 'Spanish',
  pt: 'Portuguese',
  fr: 'French',
  ht: 'Haitian Creole',
};

// Each language in its own words, for the buttons a reader taps. Someone who
// reads only Bengali can find "বাংলা"; they cannot find "Bengali".
export const LANGUAGE_NATIVE = {
  en: 'English',
  so: 'Soomaali',
  sw: 'Kiswahili',
  ar: 'العربية',
  hi: 'हिन्दी',
  bn: 'বাংলা',
  ur: 'اردو',
  ne: 'नेपाली',
  ta: 'தமிழ்',
  zh: '中文',
  ja: '日本語',
  id: 'Bahasa Indonesia',
  fil: 'Filipino',
  vi: 'Tiếng Việt',
  th: 'ไทย',
  tr: 'Türkçe',
  fa: 'فارسی',
  ps: 'پښتو',
  es: 'Español',
  pt: 'Português',
  fr: 'Français',
  ht: 'Kreyòl ayisyen',
};

// Written right to left.
export const RTL_LANGUAGES = new Set(['ar', 'ur', 'fa', 'ps']);

export function textDirection(code) {
  return RTL_LANGUAGES.has(code) ? 'rtl' : undefined;
}

/** The English name of a language, for sentences. */
export function languageName(code) {
  return LANGUAGE_LABELS[code] || code;
}

/** A language's own name for itself, for the buttons its readers tap. */
export function nativeLanguageName(code) {
  return LANGUAGE_NATIVE[code] || languageName(code);
}

/** "Español (Spanish)" for lists; just "English" where the two are the same. */
export function languageOptionLabel(code) {
  const english = languageName(code);
  const native = LANGUAGE_NATIVE[code];
  return native && native !== english ? `${native} (${english})` : english;
}

export const LANGUAGES = Object.keys(LANGUAGE_LABELS).map((value) => ({
  value,
  label: languageOptionLabel(value),
}));

export const REPORT_STATUSES = [
  { value: 'water_rising', label: 'Water rising', color: '#B0812C' },
  { value: 'road_flooded', label: 'Road flooded', color: '#C0432B' },
  { value: 'evacuating', label: 'Evacuating', color: '#83291A' },
  { value: 'all_clear', label: 'All clear', color: '#3F7D53' },
];

/** A report's status with its label and colour; an unknown one reads as the first. */
export function reportStatus(value) {
  return REPORT_STATUSES.find((status) => status.value === value) || REPORT_STATUSES[0];
}

// Enforced by the API (backend/app/routers/auth.py).
export const MIN_PASSWORD_LENGTH = 8;
