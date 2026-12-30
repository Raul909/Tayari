/**
 * Choosing which of the device's own voices reads the advice aloud.
 *
 * A browser lists its voices in no useful order, and taking the first one that
 * matches the language is how a warning in Dhaka came to be read by a compact
 * Indian voice, and English advice on a Mac by a joke voice called Albert. So:
 * the accent of the place first, then the most natural voice with that accent.
 */

// Sound effects and 1980s synthesisers that Apple ships as English voices.
const NOVELTY =
  /^(albert|bad news|bahh|bells|boing|bubbles|cellos|eddy|flo|fred|good news|grandma|grandpa|jester|junior|kathy|organ|ralph|reed|rocko|sandy|shelley|superstar|trinoids|whisper|wobble|zarvox)\b/i;

/** "bn_BD", "bn-Beng-BD" and "bn-bd" are all the same place: { lang: 'bn', region: 'bd' }. */
export function parseTag(tag) {
  const parts = String(tag || '').toLowerCase().split(/[-_]/);
  // Android still reports three old codes.
  const lang = { in: 'id', tl: 'fil', iw: 'he' }[parts[0]] || parts[0];
  const region = parts.slice(1).find((p) => /^([a-z]{2}|\d{3})$/.test(p)) || '';
  return { lang, region };
}

// Where a language has no voice from the country itself, the accents nearest to
// it: Spanish advice for Honduras sounds closer to home from Mexico than Madrid.
const NEARBY = {
  es: { es: [], '': ['419', 'mx', 'us', 'co', 'ar', 'cl', 'pe'] },
  pt: { br: [], '': ['pt'] },
  fr: { ca: [], '': ['fr'] },
};

function regionScore(want, region) {
  if (want.region && region === want.region) return 100;
  const near = NEARBY[want.lang];
  const list = near && want.region ? near[want.region] || near[''] : [];
  return list.includes(region) ? 50 : 0;
}

/** How natural a voice is likely to sound, from what its name gives away. */
function quality(voice) {
  const id = `${voice.name || ''} ${voice.voiceURI || ''}`;
  if (NOVELTY.test(voice.name || '') || /eloquence|espeak/i.test(id)) return -10;
  if (/natural|neural|premium/i.test(id)) return 4;
  if (/enhanced|siri/i.test(id)) return 3;
  if (/google/i.test(id)) return 2;
  if (/compact/i.test(id)) return 0;
  return 1;
}

/**
 * The best voice for a language as spoken in a place, or null when the device
 * has none: a Somali advisory read by an English voice is worse than silence.
 *
 * `locale` is the accent wanted ("bn-BD"); a bare "bn" accepts any.
 */
export function pickVoice(voices, locale) {
  const want = parseTag(locale);
  let best = null;
  let bestScore = -Infinity;
  for (const voice of voices || []) {
    const tag = parseTag(voice.lang);
    if (tag.lang !== want.lang) continue;
    const score = regionScore(want, tag.region) + quality(voice) * 2 + (voice.default ? 1 : 0);
    if (score > bestScore) {
      best = voice;
      bestScore = score;
    }
  }
  return best;
}

/**
 * Whether the device's voice should read this instead of Tayari's own clips.
 *
 * Yes when it is from the place and sounds natural, or when it is from the
 * place and ours is not: an Indian voice reads English advice in Delhi better
 * than our British one. A clip for a whole region ("es-419", Latin America;
 * "ar-001", standard Arabic) counts as from the place.
 */
export function deviceIsBetter(voice, locale, clipLocale) {
  const { region } = parseTag(locale);
  if (!voice || !region || parseTag(voice.lang).region !== region) return false;
  const clipRegion = parseTag(clipLocale).region;
  const clipIsLocal = clipRegion === region || /^\d+$/.test(clipRegion);
  return quality(voice) >= (clipIsLocal ? 3 : 1);
}

/**
 * Split text into sentences. Read one at a time they get the pauses a person
 * would leave, and Chrome does not go silent partway, as it does when one
 * online voice is handed a long text.
 */
export function sentences(text) {
  return String(text || '')
    .replace(/([.!?])\s+/g, '$1\n')
    .replace(/([।॥۔؟。！？])\s*/g, '$1\n')
    .split('\n')
    .map((s) => s.trim())
    .filter(Boolean);
}
