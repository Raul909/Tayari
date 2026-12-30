import 'package:isar/isar.dart';

import 'risk_level.dart';

part 'forecast.g.dart';

/// The latest forecast for one basin, kept on the phone, with the advice
/// fetched so far for each language and role.
@collection
class Forecast {
  Id id = Isar.autoIncrement;

  @Index(unique: true, replace: true)
  late String basinId;

  late String riskLevel;
  late double probability;
  int? thresholdExceedanceDays;

  // Impact assessment.
  late int peopleAtRisk;
  late int schoolsAtRisk;

  /// Clinics and hospitals together.
  late int clinicsAtRisk;

  /// Mean discharge for the last seven days, oldest first, in m³/s.
  List<double> dischargeSeries = [];

  /// Flood threshold in m³/s, drawn as a reference line on the chart.
  double floodThreshold = 0;

  // The advice, as three lists in step: a key ("en_farmer"), the text, and the
  // language it was delivered in. That can be a regional language or English
  // when the requested one could not be written reliably, and is empty for an
  // entry saved before the app kept it.
  late List<String> advisoryKeys;
  late List<String> advisoryValues;
  List<String> advisoryLangValues = [];

  DateTime lastSynced = DateTime.now();

  @ignore
  RiskLevel get level => RiskLevel.parse(riskLevel);

  String? getAdvisory(String language, String role) {
    final index = advisoryKeys.indexOf(_adviceKey(language, role));
    return index == -1 ? null : advisoryValues[index];
  }

  /// The language actually delivered for this language and role, or null if
  /// unknown. Compare with the requested language to detect a fallback.
  String? getAdvisoryLanguage(String language, String role) {
    final index = advisoryKeys.indexOf(_adviceKey(language, role));
    if (index == -1 || index >= advisoryLangValues.length) return null;
    final delivered = advisoryLangValues[index];
    return delivered.isEmpty ? null : delivered;
  }

  /// Keep the advice for a language and role, replacing any earlier one.
  void keepAdvisory(
    String text, {
    required String language,
    required String role,
    required String deliveredLanguage,
  }) {
    final key = _adviceKey(language, role);
    final index = advisoryKeys.indexOf(key);
    // Isar hands back lists of a fixed length, so they are copied to grow.
    final keys = [...advisoryKeys];
    final texts = [...advisoryValues];
    final languages = [
      ...advisoryLangValues,
      for (var i = advisoryLangValues.length; i < keys.length; i++) '',
    ];
    if (index == -1) {
      keys.add(key);
      texts.add(text);
      languages.add(deliveredLanguage);
    } else {
      texts[index] = text;
      languages[index] = deliveredLanguage;
    }
    advisoryKeys = keys;
    advisoryValues = texts;
    advisoryLangValues = languages;
  }

  static String _adviceKey(String language, String role) => '${language}_$role';
}
