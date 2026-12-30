/**
 * The reader's own choices: who the advice is written for, and in which
 * language. Kept on this device so a guest picks them once instead of on
 * every card. A signed-in person's account settings come first.
 */

import { readStoredObject, writeStored } from '@/lib/storage';

const KEY = 'tayari.prefs';

export function savePrefs(update) {
  writeStored(KEY, { ...readStoredObject(KEY), ...update });
}

// Browser language tags that name a Tayari language differently.
const BROWSER_ALIASES = { tl: 'fil' };

/** "zh-Hans-CN" → "zh", "tl-PH" → "fil". */
function languageCode(tag) {
  const code = tag.toLowerCase().split('-')[0];
  return BROWSER_ALIASES[code] || code;
}

/**
 * The language to open a place's advice in, of the ones offered there: the
 * account's choice, then this device's last choice, then the phone's own
 * language, then English. A Hindi phone in Patna opens in Hindi without anyone
 * having to find the button.
 */
export function startingLanguage(offered, accountLanguage) {
  const available = offered?.length ? offered : ['en'];
  const browser = typeof navigator === 'undefined' ? [] : navigator.languages || [navigator.language];
  const wanted = [accountLanguage, readStoredObject(KEY).language, ...browser].filter(Boolean).map(languageCode);
  return wanted.find((code) => available.includes(code)) || 'en';
}

/** The role to open with: the account's, then this device's last choice. */
export function startingRole(accountRole) {
  return accountRole || readStoredObject(KEY).role || 'general';
}
