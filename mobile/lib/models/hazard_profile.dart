import 'risk_level.dart';

/// What threatens one place: the answer to "is anything wrong here?", then
/// every hazard Tayari checked, most serious first.
class HazardProfile {
  HazardProfile._(
    this.json, {
    required this.overallRisk,
    required this.headline,
    required this.isPartial,
    required this.languages,
    required this.hazards,
    required this.screenedOut,
    required this.location,
    required this.assessedAt,
  });

  factory HazardProfile.fromJson(Map<String, dynamic> json) => HazardProfile._(
    json,
    overallRisk: RiskLevel.parse(json['overall_risk'] as String?),
    headline: json['headline'] as String? ?? '',
    isPartial: json['partial'] == true,
    languages: List<String>.from(json['languages'] as List? ?? const ['en']),
    hazards: _list(json['hazards'], HazardRisk.fromJson),
    screenedOut: List<String>.from(json['screened_out'] as List? ?? const []),
    location: json['location'] as Map<String, dynamic>?,
    assessedAt: _time(json['generated_at']),
  );

  /// The response as it arrived, for the copy kept on the phone.
  final Map<String, dynamic> json;

  final RiskLevel overallRisk;
  final String headline;

  /// Some data feeds did not answer, so a hazard may be missing.
  final bool isPartial;

  /// The languages advice for this place can be written in.
  final List<String> languages;
  final List<HazardRisk> hazards;

  /// Hazards with no physical basis at this place.
  final List<String> screenedOut;

  /// The server's name for the place.
  final Map<String, dynamic>? location;

  /// When the server assessed this. Not when the phone received it: the edge
  /// network can hand back a copy saved hours ago while the server is down, and
  /// "Updated just now" on that would be a lie about the one thing the reader
  /// needs to judge it by.
  final DateTime? assessedAt;

  /// The hazard to act on first, or null when nothing is above low.
  HazardRisk? get topHazard {
    final first = hazards.firstOrNull;
    return first != null && first.level > RiskLevel.low ? first : null;
  }
}

/// One hazard at one place, and what the level is based on.
class HazardRisk {
  HazardRisk.fromJson(Map<String, dynamic> json)
    : hazard = json['hazard'] as String,
      level = RiskLevel.parse(json['risk_level'] as String?),
      headline = json['headline'] as String? ?? '',
      summary = json['summary'] as String?,
      leadTime = json['lead_time'] as String?,
      onset = json['onset'] as String? ?? '',
      susceptibility = (json['susceptibility'] as num? ?? 0).toDouble(),
      indicators = _list(json['indicators'], Indicator.fromJson),
      events = _list(json['events'], HazardEvent.fromJson),
      sources = List<String>.from(json['data_sources'] as List? ?? const []);

  /// Which hazard: "flood", "earthquake"…
  final String hazard;
  final RiskLevel level;
  final String headline;
  final String? summary;

  /// How much warning there usually is, in words.
  final String? leadTime;

  /// How fast it arrives: "instant", "minutes", "hours", "days", "seasons".
  final String onset;

  /// How exposed the place is by nature, from 0 to 1, whatever is happening now.
  final double susceptibility;
  final List<Indicator> indicators;
  final List<HazardEvent> events;
  final List<String> sources;

  /// Quiet now, but in an area where this hazard does strike.
  bool get isExposedButQuiet => level == RiskLevel.low && susceptibility >= 0.5;
}

/// A measurement behind a level: "River discharge", "840 m³/s".
class Indicator {
  Indicator.fromJson(Map<String, dynamic> json)
    : label = json['label'] as String,
      value = '${json['value']}',
      detail = json['detail'] as String?;

  final String label;
  final String value;
  final String? detail;
}

/// Something that happened nearby, such as an earthquake.
class HazardEvent {
  HazardEvent.fromJson(Map<String, dynamic> json)
    : title = (json['detail'] ?? json['title'] ?? '') as String,
      occurredAt = _time(json['occurred_at']),
      magnitude = json['magnitude'] as num?,
      distanceKm = json['distance_km'] as num?,
      depthKm = json['depth_km'] as num?,
      url = json['url'] as String?;

  final String title;
  final DateTime? occurredAt;
  final num? magnitude;
  final num? distanceKm;
  final num? depthKm;
  final String? url;
}

List<T> _list<T>(Object? json, T Function(Map<String, dynamic>) read) => [
  for (final item in json as List? ?? const []) read(Map<String, dynamic>.from(item as Map)),
];

DateTime? _time(Object? json) => DateTime.tryParse('$json')?.toLocal();
