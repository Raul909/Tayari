'use client';

import { useEffect, useState } from 'react';
import Icon from '@/components/Icon';

/**
 * Reads text aloud with the device's own voices (the Web Speech API).
 *
 * For people who cannot read, or cannot read this language well, hearing the
 * advice is the difference between a warning and a wall of text. It costs
 * nothing and works offline. The button appears only when the device has a
 * voice for the language — a Somali advisory read in an English voice would
 * be worse than no voice at all.
 */
function voiceFor(language) {
  if (typeof window === 'undefined' || !window.speechSynthesis) return null;
  const voices = window.speechSynthesis.getVoices();
  const code = String(language || 'en').toLowerCase();
  return (
    voices.find((v) => v.lang.toLowerCase() === code) ||
    voices.find((v) => v.lang.toLowerCase().startsWith(`${code}-`)) ||
    null
  );
}

export default function ListenButton({ text, language = 'en' }) {
  const [voice, setVoice] = useState(null);
  const [speaking, setSpeaking] = useState(false);

  useEffect(() => {
    if (typeof window === 'undefined' || !window.speechSynthesis) return undefined;
    const pick = () => setVoice(voiceFor(language));
    pick();
    // Voices load asynchronously in most browsers.
    window.speechSynthesis.addEventListener?.('voiceschanged', pick);
    return () => {
      window.speechSynthesis.removeEventListener?.('voiceschanged', pick);
      window.speechSynthesis.cancel();
    };
  }, [language]);

  // A new text (another hazard or language) stops whatever was playing.
  useEffect(() => {
    if (typeof window !== 'undefined' && window.speechSynthesis) window.speechSynthesis.cancel();
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setSpeaking(false);
  }, [text]);

  if (!voice || !text) return null;

  function toggle() {
    const synth = window.speechSynthesis;
    if (speaking) {
      synth.cancel();
      setSpeaking(false);
      return;
    }
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.voice = voice;
    utterance.lang = voice.lang;
    utterance.rate = 0.92;
    utterance.onend = () => setSpeaking(false);
    utterance.onerror = () => setSpeaking(false);
    synth.cancel();
    synth.speak(utterance);
    setSpeaking(true);
  }

  return (
    <button type="button" className="btn btn-secondary btn-sm listen-button" onClick={toggle} aria-pressed={speaking}>
      <Icon name={speaking ? 'stop' : 'volume_up'} size={18} />
      {speaking ? 'Stop' : 'Listen'}
    </button>
  );
}
