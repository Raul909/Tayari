/**
 * Playing advice aloud: recorded clips from Tayari's own voice, or the
 * device's voice, one line at a time.
 *
 * Both return a `stop` function and report back once, through `onEnd` or, for
 * clips, `onFail(line)` with the line they could not play, so the caller can
 * carry on from there in the other voice.
 */

import { apiRequest } from '@/lib/http';

// A hundredth of a second of silence. iPhones let a page make sound only from
// inside a tap, and a clip takes a moment to arrive; playing this in the tap
// itself is what entitles the same audio element to play the clip afterwards.
const SILENCE =
  'data:audio/wav;base64,UklGRnQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YVAAAACAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgA==';

// A first clip nobody has asked for before has to be spoken on the server.
const CLIP_WAIT_MS = 20000;
// How much longer the title waits for the sentence after it.
const TITLE_HOLD_MS = 10000;
// Fetched before they are needed, so there is no gap between lines.
const AHEAD = 2;
// Some browsers refuse to speak without saying so. A device voice that has not
// started by now never will.
const SPEECH_WAIT_MS = 6000;
// A little slower than normal: this is read to people who need to act on it.
const SPEECH_RATE = 0.92;

export function canPlayClips() {
  return typeof Audio !== 'undefined' && typeof URL !== 'undefined' && Boolean(URL.createObjectURL);
}

const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/** The clip, or an error when it takes too long. */
function inTime(clip) {
  const late = pause(CLIP_WAIT_MS).then(() => {
    throw new Error('Clip took too long');
  });
  return Promise.race([clip, late]);
}

async function fetchClip(url, signal) {
  const response = await apiRequest(url, { signal });
  // The type is set by hand: a proxy may have relabelled it, and Safari will
  // not play a blob it cannot name.
  return URL.createObjectURL(new Blob([await response.arrayBuffer()], { type: 'audio/mpeg' }));
}

/** Play clips in order. Call from inside a tap or click. */
export function playClips(clips, { onStart, onEnd, onFail }) {
  const audio = new Audio();
  const controller = new AbortController();
  const waiting = new Map();
  let finished = false;

  function close() {
    finished = true;
    controller.abort();
    audio.onended = null;
    audio.onerror = null;
    audio.pause();
    waiting.forEach((clip) => clip.then((src) => URL.revokeObjectURL(src), () => {}));
  }

  function load(index) {
    if (index < clips.length && !waiting.has(index)) {
      const clip = fetchClip(clips[index].url, controller.signal);
      clip.catch(() => {}); // handled when its turn comes
      waiting.set(index, clip);
    }
    return waiting.get(index);
  }

  // One after another: the server speaks one line at a time, so asking for two
  // at once could get the later one first.
  function loadAhead(index, count) {
    const clip = load(index);
    if (clip && count > 1) clip.then(() => finished || loadAhead(index + 1, count - 1), () => {});
  }

  // Playing starts with two clips in hand. The first is only a title, and
  // people took the silence after it for the end. When the second is slow the
  // title goes first after all: a short silence beats a robotic voice.
  async function loadOpening() {
    const title = await inTime(load(0));
    await Promise.race([load(1), pause(TITLE_HOLD_MS)]);
    return title;
  }

  async function play(index) {
    if (index >= clips.length) {
      close();
      onEnd();
      return;
    }
    try {
      const src = await (index === 0 ? loadOpening() : inTime(load(index)));
      if (finished) return;
      audio.onended = () => play(index + 1);
      audio.onerror = () => fail(index);
      audio.src = src;
      await audio.play();
      if (index === 0 && !finished) onStart?.();
      loadAhead(index + 1, AHEAD);
    } catch {
      fail(index);
    }
  }

  function fail(index) {
    if (finished) return;
    close();
    onFail(index);
  }

  audio.src = SILENCE;
  const unlocked = audio.play();
  if (unlocked) unlocked.catch(() => {});
  play(0);
  return close;
}

/** Read lines with one of the device's voices. */
export function speakOnDevice(lines, voice, { onStart, onEnd }) {
  const synth = window.speechSynthesis;
  let finished = false;

  function close() {
    finished = true;
    synth.cancel();
  }

  function finish() {
    if (finished) return;
    close();
    onEnd();
  }

  const silent = setTimeout(finish, SPEECH_WAIT_MS);
  synth.cancel();
  // Held in an array because Chrome forgets an utterance nothing refers to,
  // and its `onend` with it.
  const queue = lines.map((line, index) => {
    const utterance = new SpeechSynthesisUtterance(line);
    utterance.voice = voice;
    utterance.lang = voice.lang;
    utterance.rate = SPEECH_RATE;
    utterance.onstart = () => {
      clearTimeout(silent);
      if (index === 0 && !finished) onStart?.();
    };
    utterance.onend = () => {
      if (index === queue.length - 1) finish();
    };
    utterance.onerror = finish;
    return utterance;
  });
  queue.forEach((utterance) => synth.speak(utterance));

  return () => {
    clearTimeout(silent);
    close();
  };
}
