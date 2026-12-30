import 'dart:async';
import 'dart:typed_data';

import 'package:flutter_test/flutter_test.dart';
import 'package:tayari_mobile/models/advice.dart';
import 'package:tayari_mobile/models/user_prefs.dart';
import 'package:tayari_mobile/services/speech/advice_reader.dart';
import 'package:tayari_mobile/services/speech/speaker.dart';
import 'package:tayari_mobile/services/speech/voices.dart';

DeviceVoice voice(
  String name,
  String locale, {
  String quality = 'high',
  bool network = false,
  String features = '',
}) => {
  'name': name,
  'locale': locale,
  'quality': quality,
  'network_required': network ? '1' : '0',
  'features': features,
};

final _dhaka = voice('bn-bd-x-ban-local', 'bn-BD');
final _delhi = voice('bn-in-x-bnf-local', 'bn-IN');

class _FakeSpeaker implements Speaker {
  _FakeSpeaker([this.installed = const []]);
  final List<DeviceVoice> installed;
  final heard = <String>[];
  Completer<void>? hold;

  @override
  Future<List<DeviceVoice>> voices() async => installed;
  @override
  Future<bool> speaks(String language) async => false;
  @override
  Future<void> play(Uint8List mp3) async {
    heard.add('clip ${mp3.single}');
    await hold?.future;
  }

  @override
  Future<void> say(String line, DeviceVoice voice) async => heard.add('${voice['locale']} $line');
  @override
  Future<void> stop() async => heard.add('stop');
  @override
  Future<void> dispose() async {}
}

const _speech = {
  'locale': 'bn-BD',
  'clips': [
    {'text': 'বন্যা', 'url': '/api/speech/a/0.mp3'},
    {'text': 'পানি বাড়ছে।', 'url': '/api/speech/a/1.mp3'},
    {'text': 'সরে যান।', 'url': '/api/speech/a/2.mp3'},
  ],
};

Future<AdviceReader> _reader(
  _FakeSpeaker speaker, {
  Object? speech = _speech,
  int failFrom = 99,
  Map<int, Duration> slow = const {},
}) async {
  final reader = AdviceReader(
    speaker: speaker,
    fetchClip: (url) async {
      final line = int.parse(url.split('/').last.split('.').first);
      if (line >= failFrom) throw Exception('no signal');
      if (slow[line] case final delay?) await Future<void>.delayed(delay);
      return Uint8List.fromList([line]);
    },
    parts: const ['বন্যা', 'পানি বাড়ছে।', 'সরে যান।'],
    language: 'bn',
    country: 'BD',
    speech: Speech.tryParse(speech),
  );
  await reader.findVoice();
  return reader;
}

void main() {
  group('the phone\'s voices', () {
    test('the accent follows the country', () {
      expect(pickVoice([_delhi, _dhaka], 'bn', 'BD'), _dhaka);
      expect(pickVoice([_dhaka, _delhi], 'bn', 'in'), _delhi);
      expect(pickVoice([_delhi], 'bn', 'BD'), _delhi);
      expect(pickVoice([_delhi], 'so', 'SO'), isNull);
    });

    test('Spanish for Honduras sounds nearer Mexico than Madrid', () {
      final voices = [voice('a', 'es-ES'), voice('b', 'es-MX')];
      expect(pickVoice(voices, 'es', 'HN')!['locale'], 'es-MX');
      expect(pickVoice(voices, 'es', 'ES')!['locale'], 'es-ES');
    });

    test('one that needs a signal, or is not installed, is no use offline', () {
      final online = voice('n', 'bn-BD', quality: 'very high', network: true);
      expect(pickVoice([online, _delhi], 'bn', 'BD'), _delhi);
      expect(pickVoice([online], 'bn', 'BD'), online);
      expect(
        pickVoice([voice('m', 'bn-BD', features: 'networkTimeoutMs\tnotInstalled')], 'bn', 'BD'),
        isNull,
      );
    });

    test('they read when they are as local and natural as our clips', () {
      expect(deviceIsBetter(_dhaka, 'BD', 'bn-BD'), isFalse);
      expect(deviceIsBetter(voice('v', 'bn-BD', quality: 'very high'), 'BD', 'bn-BD'), isTrue);
      expect(deviceIsBetter(voice('e', 'en-IN'), 'IN', 'en-GB'), isTrue);
      expect(deviceIsBetter(_dhaka, null, 'bn-BD'), isFalse);
    });

    test('every language Tayari writes can find its voice', () {
      const androidNames = {'id': 'in-ID', 'fil': 'tl-PH'};
      for (final option in kLanguageOptions) {
        final listed = voice('v', androidNames[option.value] ?? '${option.value}-XX');
        expect(pickVoice([listed], option.value, null), listed, reason: option.value);
      }
    });

    test('sentences keep decimals whole and end at a danda', () {
      expect(sentences('M5.8 hit. Go now!'), ['M5.8 hit.', 'Go now!']);
      expect(sentences('পানি বাড়ছে। সরে যান।'), ['পানি বাড়ছে।', 'সরে যান।']);
    });
  });

  group('reading', () {
    test('plays the clips in order', () async {
      final speaker = _FakeSpeaker([_dhaka]);
      final reader = await _reader(speaker);
      await reader.read();
      expect(speaker.heard, ['clip 0', 'clip 1', 'clip 2']);
      expect(reader.state, Reading.idle);
    });

    test('carries on from the same line in the phone\'s voice when clips stop', () async {
      final speaker = _FakeSpeaker([_dhaka]);
      final reader = await _reader(speaker, failFrom: 2);
      await reader.read();
      expect(speaker.heard, ['clip 0', 'clip 1', 'bn-BD সরে যান।']);

      speaker.heard.clear();
      await reader.read(); // the next tap makes a sound at once
      expect(speaker.heard.first, 'bn-BD বন্যা');
    });

    test('one voice reads it all when only the title could be fetched', () async {
      final speaker = _FakeSpeaker([_dhaka]);
      final reader = await _reader(speaker, failFrom: 1);
      await reader.read();
      expect(speaker.heard, ['bn-BD বন্যা', 'bn-BD পানি বাড়ছে।', 'bn-BD সরে যান।']);
    });

    testWidgets('a slow first sentence delays the title, but keeps our voice', (tester) async {
      final speaker = _FakeSpeaker([_dhaka]);
      const slow = {0: Duration(seconds: 15), 1: Duration(seconds: 25)};
      final reading = (await _reader(speaker, slow: slow)).read();
      await tester.pump(const Duration(seconds: 15));
      await tester.pump(const Duration(seconds: 9));
      expect(speaker.heard, isEmpty);
      await tester.pump(const Duration(seconds: 1));
      expect(speaker.heard, ['clip 0']);
      await tester.pump(const Duration(seconds: 15));
      await reading;
      expect(speaker.heard, ['clip 0', 'clip 1', 'clip 2']);
    });

    test('tries the clips again when the phone has no voice of its own', () async {
      final speaker = _FakeSpeaker();
      final reader = await _reader(speaker, failFrom: 0);
      await reader.read();
      expect(speaker.heard, isEmpty);
      expect((reader.state, reader.canRead), (Reading.idle, true));
    });

    test('stop is final', () async {
      final speaker = _FakeSpeaker([_dhaka])..hold = Completer();
      final reader = await _reader(speaker);
      final reading = reader.read();
      await pumpEventQueue();
      expect(reader.state, Reading.playing);
      await reader.stop();
      speaker.hold!.complete();
      await reading;
      expect(speaker.heard, ['clip 0', 'stop']);
      expect(reader.state, Reading.idle);
    });

    test('no voice at all means no button', () async {
      expect((await _reader(_FakeSpeaker(), speech: null)).canRead, isFalse);
      expect((await _reader(_FakeSpeaker([_dhaka]), speech: null)).canRead, isTrue);
    });
  });
}
