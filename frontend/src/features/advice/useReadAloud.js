import { useCallback, useEffect, useRef, useState } from 'react';
import { canPlayClips, playClips, speakOnDevice } from './speak';
import { deviceIsBetter, pickVoice, sentences } from './voices';

/**
 * Reading `parts` aloud, in the accent of `country`.
 *
 * Two voices can do it: Tayari's own, sent as short clips when there is a
 * tested one for this language (`speech`, from the API), and the device's,
 * which works offline.
 *
 *   available  whether either voice speaks this language
 *   state      'idle', 'loading' or 'playing'
 *   toggle     start or stop. Call it from inside a tap or click.
 */
export function useReadAloud({ parts, language, country, speech }) {
  const locale = country ? `${language}-${country}` : language;
  const text = parts.join('\n');
  const clips = speech && canPlayClips() ? speech.clips : null;
  const voice = useDeviceVoice(locale);

  const [state, setState] = useState('idle');
  const stopPlaying = useRef(null);
  // Clips that failed once are not tried again for this advice: the next tap
  // should make a sound at once.
  const clipsFailed = useRef(false);

  const stop = useCallback(() => {
    stopPlaying.current?.();
    stopPlaying.current = null;
    setState('idle');
  }, []);

  // Another hazard or language, or leaving the page, stops whatever was playing.
  useEffect(() => {
    clipsFailed.current = false;
    return stop;
  }, [text, locale, stop]);

  const events = { onStart: () => setState('playing'), onEnd: stop };

  function playOnDevice(lines) {
    if (voice) stopPlaying.current = speakOnDevice(lines, voice, events);
    else stop();
  }

  function playOwnVoice() {
    stopPlaying.current = playClips(clips, {
      ...events,
      onFail: (line) => {
        clipsFailed.current = true;
        playOnDevice(clips.slice(line).map((clip) => clip.text));
      },
    });
  }

  // The device's voice is free and instant, so it is used when it is at least
  // as local and natural as the clips, or when its owner is saving data.
  function deviceFirst() {
    if (!clips) return true;
    if (!voice) return false;
    return (
      clipsFailed.current ||
      Boolean(navigator.connection?.saveData) ||
      deviceIsBetter(voice, locale, speech.locale)
    );
  }

  function toggle() {
    if (state !== 'idle') {
      stop();
      return;
    }
    setState('loading');
    if (deviceFirst()) playOnDevice(parts.flatMap(sentences));
    else playOwnVoice();
  }

  return { available: Boolean(text && (voice || clips)), state, toggle };
}

/** The device's best voice for a locale, or null when it has none. */
function useDeviceVoice(locale) {
  const [voice, setVoice] = useState(null);

  useEffect(() => {
    const synth = window.speechSynthesis;
    if (!synth) return undefined;
    const pick = () => setVoice(pickVoice(synth.getVoices(), locale));
    pick();
    // Voices load asynchronously in most browsers.
    synth.addEventListener?.('voiceschanged', pick);
    return () => synth.removeEventListener?.('voiceschanged', pick);
  }, [locale]);

  return voice;
}
