'use client';

/**
 * The reader's own choices: who the advice is written for, and in which
 * language. Kept on this device so a guest picks them once instead of on
 * every card. A signed-in person's account settings come first.
 */

const KEY = 'tayari.prefs';

export function readPrefs() {
  if (typeof window === 'undefined') return {};
  try {
    const value = JSON.parse(window.localStorage.getItem(KEY) || '{}');
    return value && typeof value === 'object' ? value : {};
  } catch {
    return {};
  }
}

export function savePrefs(update) {
  try {
    window.localStorage.setItem(KEY, JSON.stringify({ ...readPrefs(), ...update }));
  } catch {
    /* storage blocked: the choice lasts for this card only */
  }
}

// Browser language tags that name a Tayari language differently.
const BROWSER_ALIASES = { tl: 'fil', fil: 'fil', 'zh-hans': 'zh', 'zh-cn': 'zh', 'zh-sg': 'zh' };

function asTayari(tag) {
  const code = String(tag || '').toLowerCase();
  return BROWSER_ALIASES[code] || BROWSER_ALIASES[code.split('-')[0]] || code.split('-')[0];
}

/**
 * The language to open a place's advice in, of the ones offered there: the
 * account's choice, then this device's last choice, then the phone's own
 * language, then English. A Hindi phone in Patna opens in Hindi without anyone
 * having to find the button.
 */
export function startingLanguage(offered, accountLanguage) {
  const list = offered && offered.length ? offered : ['en'];
  const browser =
    typeof navigator === 'undefined' ? [] : navigator.languages || [navigator.language];
  for (const candidate of [accountLanguage, readPrefs().language, ...browser]) {
    if (!candidate) continue;
    const code = asTayari(candidate);
    if (list.includes(code)) return code;
  }
  return 'en';
}

/** The role to open with: the account's, then this device's last choice. */
export function startingRole(accountRole) {
  return accountRole || readPrefs().role || 'general';
}
