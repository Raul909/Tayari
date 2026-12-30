/// What to do about one hazard at one place, written for one kind of reader in
/// one language.
class Advice {
  const Advice({
    required this.title,
    required this.body,
    required this.actions,
    required this.language,
    required this.requestedLanguage,
    required this.isAiGenerated,
    this.speech,
  });

  factory Advice.fromJson(Map<String, dynamic> json) {
    final advisory = json['advisory'] as Map;
    final language = advisory['language'] as String? ?? 'en';
    return Advice(
      title: advisory['title'] as String? ?? '',
      body: advisory['body'] as String? ?? '',
      actions: List<String>.from(advisory['actions'] as List? ?? const []),
      language: language,
      requestedLanguage: advisory['requested_language'] as String? ?? language,
      isAiGenerated: advisory['ai_generated'] == true,
      speech: Speech.tryParse(json['speech']),
    );
  }

  final String title;
  final String body;

  /// The steps to take, in order.
  final List<String> actions;

  /// The language it is written in, which can differ from [requestedLanguage]
  /// when that could not be written reliably.
  final String language;
  final String requestedLanguage;
  final bool isAiGenerated;

  /// The advice as sound, when Tayari has a tested voice for the language.
  final Speech? speech;
}

/// Advice read aloud by the server, a short clip for each line.
class Speech {
  const Speech({required this.locale, required this.clips});

  /// The accent it is spoken in: "bn-BD".
  final String locale;
  final List<Clip> clips;

  static Speech? tryParse(Object? json) {
    if (json is! Map) return null;
    final clips = [
      for (final clip in json['clips'] as List? ?? const [])
        (text: '${(clip as Map)['text']}', url: '${clip['url']}'),
    ];
    return clips.isEmpty ? null : Speech(locale: '${json['locale']}', clips: clips);
  }
}

/// One line of advice, and where to fetch it as sound.
typedef Clip = ({String text, String url});
