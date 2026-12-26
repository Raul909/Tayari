import 'package:audioplayers/audioplayers.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_tts/flutter_tts.dart';

import 'voices.dart';

/// One line of advice as the server speaks it.
typedef Clip = ({String text, String url});

/// The clips in an advisory response's `speech`, and the accent they are in.
({String locale, List<Clip> clips})? parseSpeech(Object? json) {
  if (json is! Map) return null;
  final clips = [
    for (final c in json['clips'] as List? ?? const [])
      (text: '${(c as Map)['text']}', url: '${c['url']}'),
  ];
  return clips.isEmpty ? null : (locale: '${json['locale']}', clips: clips);
}

/// The phone's speaker: plays a clip, or speaks a line in one of its voices.
/// Both finish when the sound does.
class Speaker {
  final _tts = FlutterTts();
  AudioPlayer? _player;

  Future<List<DeviceVoice>> voices() async => [
        for (final v in await _tts.getVoices as List? ?? const [])
          (v as Map).map((key, value) => MapEntry('$key', '$value')),
      ];

  /// For speech engines that speak a language without listing their voices.
  Future<bool> speaks(String language) async {
    final ok = await _tts.isLanguageAvailable(language);
    return ok == true || ok == 1;
  }

  Future<void> play(Uint8List mp3) async {
    final player = _player ??= AudioPlayer();
    final finished = player.onPlayerComplete.first..ignore();
    await player.play(BytesSource(mp3, mimeType: 'audio/mpeg'));
    await finished;
  }

  Future<void> say(String line, DeviceVoice voice) async {
    await _tts.awaitSpeakCompletion(true);
    if (voice['name'] == null) {
      await _tts.setLanguage(voice['locale']!);
    } else {
      await _tts.setVoice({'name': voice['name']!, 'locale': voice['locale']!});
    }
    await _tts.setSpeechRate(0.45);
    await _tts.speak(line);
  }

  Future<void> stop() async {
    await _player?.stop();
    await _tts.stop();
  }

  Future<void> dispose() async {
    await _tts.stop();
    await _player?.dispose();
  }
}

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
    Object? speech,
  }) : _speech = parseSpeech(speech);

  final Speaker speaker;
  final Future<Uint8List> Function(String url) fetchClip;
  final List<String> parts;
  final String language;
  final String? country;
  final ({String locale, List<Clip> clips})? _speech;

  /// A line nobody has asked for before has to be spoken on the server first.
  static const _wait = Duration(seconds: 20);

  final _clips = <int, Future<Uint8List>>{};
  DeviceVoice? _voice;
  bool _clipsFailed = false;
  bool _disposed = false;
  int _run = 0;

  Reading state = Reading.idle;

  /// No button without a voice for the language: Somali advice read by an
  /// English voice would be worse than none.
  bool get canRead => parts.any((p) => p.isNotEmpty) && (_speech != null || _voice != null);

  Future<void> findVoice() async {
    try {
      _voice = pickVoice(await speaker.voices(), language, country);
      if (_voice == null && await speaker.speaks(language)) _voice = {'locale': language};
    } catch (_) {
      // No speech engine on this phone.
    }
    if (!_disposed) notifyListeners();
  }

  void _set(Reading next) {
    if (_disposed || state == next) return;
    state = next;
    notifyListeners();
  }

  Future<Uint8List> _clip(int line) => _clips[line] ??= fetchClip(_speech!.clips[line].url);

  /// One after another: the server speaks one line at a time, so asking for
  /// two at once could get the later one first.
  Future<void> _fetchAhead(int line, int count, int run) async {
    for (var i = line; i < line + count && i < _speech!.clips.length && run == _run && !_clipsFailed; i++) {
      await _clip(i);
    }
  }

  Future<void> stop() async {
    _run++;
    _set(Reading.idle);
    await speaker.stop();
  }

  Future<void> read() async {
    final run = ++_run;
    _set(Reading.loading);
    var lines = parts.expand(sentences).toList();
    final speech = _speech;
    if (speech != null && !(_voice != null && (_clipsFailed || deviceIsBetter(_voice, country, speech.locale)))) {
      var line = 0;
      try {
        for (; line < speech.clips.length; line++) {
          final mp3 = await _clip(line).timeout(_wait);
          if (run != _run) return;
          // Fetched before they are needed, so there is no gap between lines.
          _fetchAhead(line + 1, 2, run).ignore();
          _set(Reading.playing);
          await speaker.play(mp3);
          if (run != _run) return;
        }
      } catch (_) {
        if (run != _run) return;
        // Not tried again for this advice: the next tap should make a sound.
        _clipsFailed = true;
        _clips.clear();
      }
      lines = [for (final clip in speech.clips.skip(line)) clip.text];
    }
    final voice = _voice;
    if (voice != null) {
      try {
        for (final line in lines) {
          _set(Reading.playing);
          await speaker.say(line, voice);
          if (run != _run) return;
        }
      } catch (_) {
        if (run != _run) return;
      }
    }
    _set(Reading.idle);
  }

  @override
  void dispose() {
    _disposed = true;
    _run++;
    speaker.dispose().ignore();
    super.dispose();
  }
}
