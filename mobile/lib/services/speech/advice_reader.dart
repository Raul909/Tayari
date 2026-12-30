import 'package:flutter/foundation.dart';

import '../../models/advice.dart';
import 'speaker.dart';
import 'voices.dart';

enum Reading { idle, loading, playing }

/// Reads advice aloud, in the accent of the place it is about.
///
/// Two voices can do it: Tayari's own, sent as short clips when there is a
/// tested one for the language, and the phone's, which works with no signal.
/// If a clip does not arrive, the phone carries on from the same line.
class AdviceReader extends ChangeNotifier {
  AdviceReader({
    required this.speaker,
    required this.fetchClip,
    required this.parts,
    required this.language,
    this.country,
    this.speech,
  });

  final Speaker speaker;
  final Future<Uint8List> Function(String url) fetchClip;
  final List<String> parts;
  final String language;
  final String? country;
  final Speech? speech;

  /// A line nobody has asked for before has to be spoken on the server first.
  static const _wait = Duration(seconds: 20);

  /// How much longer the title waits for the sentence after it.
  static const _titleHold = Duration(seconds: 10);

  /// How many lines are fetched ahead of the one being heard.
  static const _ahead = 2;

  final _fetched = <int, Future<Uint8List>>{};
  DeviceVoice? _voice;
  bool _clipsFailed = false;
  bool _disposed = false;

  /// Which reading this is, so one that was stopped knows to end.
  int _run = 0;

  Reading state = Reading.idle;

  /// No button without a voice for the language: Somali advice read by an
  /// English voice would be worse than none.
  bool get canRead => parts.any((p) => p.isNotEmpty) && (speech != null || _voice != null);

  Future<void> findVoice() async {
    try {
      _voice = pickVoice(await speaker.voices(), language, country);
      if (_voice == null && await speaker.speaks(language)) _voice = {'locale': language};
    } catch (_) {
      // No speech engine on this phone.
    }
    if (!_disposed) notifyListeners();
  }

  Future<void> stop() async {
    _run++;
    _set(Reading.idle);
    await speaker.stop();
  }

  Future<void> read() async {
    final run = ++_run;
    _set(Reading.loading);
    final speech = this.speech;
    final lines = speech != null && !_prefersPhone(speech)
        ? await _playClips(speech.clips, run)
        : parts.expand(sentences).toList();
    await _say(lines, run);
    if (run == _run) _set(Reading.idle);
  }

  bool _prefersPhone(Speech speech) =>
      _voice != null && (_clipsFailed || deviceIsBetter(_voice, country, speech.locale));

  /// Plays the clips in order. Returns the lines left for the phone to say:
  /// none, unless a clip did not arrive.
  Future<List<String>> _playClips(List<Clip> clips, int run) async {
    for (var line = 0; line < clips.length; line++) {
      try {
        final mp3 = await (line == 0 ? _opening(clips) : _clip(clips, line).timeout(_wait));
        if (run != _run) return const [];
        // Fetched before they are needed, so there is no gap between lines.
        _fetchAhead(clips, line + 1, run).ignore();
        _set(Reading.playing);
        await speaker.play(mp3);
      } catch (_) {
        if (run != _run) return const [];
        // Not tried again for this advice: the next tap should make a sound.
        _clipsFailed = true;
        _fetched.clear();
        return [for (final clip in clips.skip(line)) clip.text];
      }
      if (run != _run) return const [];
    }
    return const [];
  }

  /// Speaks the lines in the phone's voice, if it has one for the language.
  Future<void> _say(List<String> lines, int run) async {
    final voice = _voice;
    if (voice == null) return;
    try {
      for (final line in lines) {
        if (run != _run) return;
        _set(Reading.playing);
        await speaker.say(line, voice);
      }
    } catch (_) {
      // The phone's speech engine gave up; so does the reading.
    }
  }

  Future<Uint8List> _clip(List<Clip> clips, int line) =>
      _fetched[line] ??= fetchClip(clips[line].url);

  /// Reading starts with two clips in hand. The first is only a title, and
  /// people took the silence after it for the end. When the second is slow the
  /// title goes first after all: a short silence beats a robotic voice.
  Future<Uint8List> _opening(List<Clip> clips) async {
    final title = await _clip(clips, 0).timeout(_wait);
    if (clips.length > 1) await _clip(clips, 1).timeout(_titleHold, onTimeout: () => title);
    return title;
  }

  /// One after another: the server speaks one line at a time, so asking for
  /// two at once could get the later one first.
  Future<void> _fetchAhead(List<Clip> clips, int from, int run) async {
    for (var line = from; line < from + _ahead && line < clips.length; line++) {
      if (run != _run || _clipsFailed) return;
      await _clip(clips, line);
    }
  }

  void _set(Reading next) {
    if (_disposed || state == next) return;
    state = next;
    notifyListeners();
  }

  @override
  void dispose() {
    _disposed = true;
    _run++;
    speaker.dispose().ignore();
    super.dispose();
  }
}
