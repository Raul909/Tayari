/// Choosing which of the phone's own voices reads the advice aloud. The same
/// rules as the website (frontend/src/features/advice/voices.js): the accent of the place
/// first, then the most natural voice with that accent.
library;

typedef DeviceVoice = Map<String, String>;

/// "bn_BD", "bn-Beng-BD" and "bn-bd" are all the same place: ('bn', 'bd').
(String, String) parseTag(String? tag) {
  final parts = (tag ?? '').toLowerCase().split(RegExp('[-_]'));
  // Android still reports three old codes.
  final language = const {'in': 'id', 'tl': 'fil', 'iw': 'he'}[parts.first] ?? parts.first;
  final region = parts.skip(1).firstWhere(RegExp(r'^([a-z]{2}|\d{3})$').hasMatch, orElse: () => '');
  return (language, region);
}

/// Where a language has no voice from the country itself, the accents nearest
/// to it: Spanish for Honduras sounds closer to home from Mexico than Madrid.
const _nearby = {
  'es': {
    'es': <String>[],
    '': ['419', 'mx', 'us', 'co', 'ar', 'cl', 'pe'],
  },
  'pt': {
    'br': <String>[],
    '': ['pt'],
  },
  'fr': {
    'ca': <String>[],
    '': ['fr'],
  },
};

int _regionScore(String language, String want, String region) {
  if (want.isEmpty) return 0;
  if (region == want) return 100;
  final near = _nearby[language];
  return (near?[want] ?? near?[''] ?? const []).contains(region) ? 50 : 0;
}

/// How natural the phone says a voice is.
int _quality(DeviceVoice voice) =>
    const {'very high': 4, 'high': 2, 'normal': 1}[voice['quality']] ?? 0;

/// The best installed voice for a language as spoken in a place, or null.
///
/// A voice that needs a connection is the last choice: the phone's voice is
/// what is left to rely on when there is no signal.
DeviceVoice? pickVoice(Iterable<DeviceVoice> voices, String language, String? country) {
  DeviceVoice? best;
  var bestScore = -1000;
  for (final voice in voices) {
    final (spoken, region) = parseTag(voice['locale']);
    if (spoken != language || (voice['features'] ?? '').contains('notInstalled')) continue;
    final score =
        _regionScore(language, (country ?? '').toLowerCase(), region) +
        _quality(voice) * 2 -
        (voice['network_required'] == '1' ? 200 : 0);
    if (score > bestScore) {
      best = voice;
      bestScore = score;
    }
  }
  return best;
}

/// Whether the phone's voice should read this instead of Tayari's own clips:
/// when it is from the place and sounds natural, or is from the place and ours
/// is not. A clip for a whole region ("es-419", "ar-001") counts as from it.
bool deviceIsBetter(DeviceVoice? voice, String? country, String? clipLocale) {
  final region = (country ?? '').toLowerCase();
  if (voice == null || region.isEmpty || parseTag(voice['locale']).$2 != region) return false;
  final clipRegion = parseTag(clipLocale).$2;
  final clipIsLocal = clipRegion == region || RegExp(r'^\d+$').hasMatch(clipRegion);
  return _quality(voice) >= (clipIsLocal ? 3 : 1);
}

/// Sentences, so each gets the pause a person would leave after it.
List<String> sentences(String text) => text
    .replaceAllMapped(RegExp(r'([.!?])\s+'), (m) => '${m[1]}\n')
    .replaceAllMapped(RegExp(r'([।॥۔؟。！？])\s*'), (m) => '${m[1]}\n')
    .split('\n')
    .map((s) => s.trim())
    .where((s) => s.isNotEmpty)
    .toList();
