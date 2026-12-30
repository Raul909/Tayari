// Which of a device's voices reads the advice. Run: npm test
import assert from 'node:assert/strict';
import test from 'node:test';

import { deviceIsBetter, parseTag, pickVoice, sentences } from '../src/features/advice/voices.js';

const voice = (name, lang, voiceURI = name) => ({ name, lang, voiceURI });
const PIYA = voice('Piya', 'bn-IN', 'com.apple.voice.compact.bn-IN.Piya');
const NABANITA = voice('Microsoft Nabanita Online (Natural) - Bangla (Bangladesh)', 'bn-BD');
const BASHKAR = voice('Microsoft Bashkar Online (Natural) - Bangla (India)', 'bn-IN');

test('the accent follows the country', () => {
  const voices = [PIYA, BASHKAR, NABANITA];
  assert.equal(pickVoice(voices, 'bn-bd'), NABANITA);
  assert.equal(pickVoice(voices, 'bn-in'), BASHKAR);
});

test('another accent is better than silence', () => {
  assert.equal(pickVoice([PIYA], 'bn-bd'), PIYA);
});

test('no voice for the language is no voice', () => {
  assert.equal(pickVoice([voice('Samantha', 'en-US')], 'so-so'), null);
  assert.equal(pickVoice([voice('Satu', 'fi-FI')], 'fil-ph'), null);
  assert.equal(pickVoice([], 'en'), null);
});

test('joke voices never read a warning', () => {
  const voices = [voice('Albert', 'en-US'), voice('Zarvox', 'en-US'), voice('Samantha', 'en-US')];
  assert.equal(pickVoice(voices, 'en-ke').name, 'Samantha');
});

test('Spanish for Honduras sounds nearer Mexico than Madrid', () => {
  const voices = [voice('Mónica', 'es-ES'), voice('Paulina', 'es-MX')];
  assert.equal(pickVoice(voices, 'es-hn').name, 'Paulina');
  assert.equal(pickVoice(voices, 'es-es').name, 'Mónica');
});

test('tags as Android and Apple write them', () => {
  assert.deepEqual(parseTag('bn_BD'), { lang: 'bn', region: 'bd' });
  assert.deepEqual(parseTag('zh-Hans-CN'), { lang: 'zh', region: 'cn' });
  assert.deepEqual(parseTag('in_ID'), { lang: 'id', region: 'id' });
  assert.deepEqual(parseTag('es-419'), { lang: 'es', region: '419' });
});

test('the device reads when it is as local and natural as our clips', () => {
  assert.equal(deviceIsBetter(NABANITA, 'bn-bd', 'bn-BD'), true);
  assert.equal(deviceIsBetter(PIYA, 'bn-bd', 'bn-BD'), false); // wrong country
  assert.equal(deviceIsBetter(PIYA, 'bn-in', 'bn-IN'), false); // right country, robotic
  assert.equal(deviceIsBetter(voice('English India', 'en_IN'), 'en-in', 'en-GB'), true);
  assert.equal(deviceIsBetter(voice('Spanish Mexico', 'es_MX'), 'es-mx', 'es-419'), false);
  assert.equal(deviceIsBetter(null, 'bn-bd', 'bn-BD'), false);
});

test('sentences keep decimals whole and end at a danda', () => {
  assert.deepEqual(sentences('M5.8 hit. Go now!'), ['M5.8 hit.', 'Go now!']);
  assert.deepEqual(sentences('পানি বাড়ছে। সরে যান।'), ['পানি বাড়ছে।', 'সরে যান।']);
});
