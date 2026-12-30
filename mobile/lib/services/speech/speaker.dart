import 'dart:typed_data';

import 'package:audioplayers/audioplayers.dart';
import 'package:flutter_tts/flutter_tts.dart';

import 'voices.dart';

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
