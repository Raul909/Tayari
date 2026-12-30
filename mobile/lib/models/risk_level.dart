/// How serious a risk is, mildest first.
enum RiskLevel {
  low('Low', 'All clear for now'),
  moderate('Moderate', 'Stay alert'),
  high('High', 'Take action'),
  extreme('Extreme', 'Act now — danger');

  const RiskLevel(this.label, this.answer);

  /// The level in a word, for lists.
  final String label;

  /// The level as an answer to "am I safe here?", for headings.
  final String answer;

  /// The level as the API writes it: "HIGH".
  String get code => name.toUpperCase();

  bool operator >(RiskLevel other) => index > other.index;

  /// The level for the API's name, or null when it gives none.
  static RiskLevel? tryParse(String? code) {
    final wanted = code?.toUpperCase();
    return values.where((level) => level.code == wanted).firstOrNull;
  }

  static RiskLevel parse(String? code) => tryParse(code) ?? low;
}
