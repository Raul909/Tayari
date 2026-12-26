'use client';

import { useEffect, useRef, useState } from 'react';
import Icon from '@/components/Icon';
import { canPlayClips, playClips, speakOnDevice } from '@/lib/speak';
import { deviceIsBetter, pickVoice, sentences } from '@/lib/voices';

/**
 * Reads advice aloud, in the accent of the place it is about.
 *
 * For people who cannot read, or cannot read this language well, hearing the
 * advice is the difference between a warning and a wall of text. Two voices can
 * do it: Tayari's own, sent as short clips when there is a tested one for this
 * language (`speech`, from the API), and the device's, which works offline. The
 * button appears only when one of them speaks the language — a Somali advisory
 * read in an English voice would be worse than no voice at all.
 */
export default function ListenButton({ parts, language = 'en', country, speech }) {
  const [voice, setVoice] = useState(null);
  const [state, setState] = useState('idle'); // idle, loading or playing
  const stop = useRef(null);
  // Clips that failed once are not tried again for this advice: the next tap
  // should make a sound at once.
  const clipsFailed = useRef(false);

  const locale = country ? `${language}-${country}` : language;
  const text = parts.join('\n');
  const clips = speech && canPlayClips() ? speech.clips : null;

  useEffect(() => {
    if (typeof window === 'undefined' || !window.speechSynthesis) return undefined;
    const pick = () => setVoice(pickVoice(window.speechSynthesis.getVoices(), locale));
    pick();
    // Voices load asynchronously in most browsers.
    window.speechSynthesis.addEventListener?.('voiceschanged', pick);
    return () => window.speechSynthesis.removeEventListener?.('voiceschanged', pick);
  }, [locale]);

  // Another hazard or language, or leaving the page, stops whatever was playing.
  useEffect(() => {
    clipsFailed.current = false;
    return () => {
      stop.current?.();
      stop.current = null;
      setState('idle');
    };
  }, [text, locale]);

  if ((!voice && !clips) || !text) return null;

  function done() {
    stop.current = null;
    setState('idle');
  }

  function playOnDevice(lines) {
    if (!voice) {
      done();
      return;
    }
    stop.current = speakOnDevice(lines, voice, { onStart: () => setState('playing'), onEnd: done });
  }

  function toggle() {
    if (state !== 'idle') {
      stop.current?.();
      done();
      return;
    }
    setState('loading');
    // The device's voice is free and instant, so it is used when it is at least
    // as local and natural as the clips, or when its owner is saving data.
    const deviceFirst =
      voice &&
      (clipsFailed.current || navigator.connection?.saveData || deviceIsBetter(voice, locale, speech?.locale));
    if (!clips || deviceFirst) {
      playOnDevice(parts.flatMap(sentences));
      return;
    }
    stop.current = playClips(clips, {
      onStart: () => setState('playing'),
      onEnd: done,
      onFail: (line) => {
        clipsFailed.current = true;
        playOnDevice(clips.slice(line).map((clip) => clip.text));
      },
    });
  }

  return (
    <button
      type="button"
      className="btn btn-secondary btn-sm listen-button"
      onClick={toggle}
      aria-pressed={state !== 'idle'}
      aria-busy={state === 'loading'}
    >
      <Icon name={state === 'idle' ? 'volume_up' : 'stop'} size={18} />
      {{ idle: 'Listen', loading: 'Loading', playing: 'Stop' }[state]}
    </button>
  );
}
