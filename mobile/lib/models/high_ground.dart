/// Where the nearest ground that is safe from a flood or a tsunami is.
class HighGround {
  HighGround.fromJson(Map<String, dynamic> json)
    : isAlreadyHigh = json['already_high'] == true,
      elevationM = json['elevation_m'] as num?,
      neededM = json['needed_m'] as num?,
      target = json['target'] is Map
          ? HighGroundTarget.fromJson(Map<String, dynamic>.from(json['target'] as Map))
          : null,
      note = json['note'] as String? ?? '';

  /// The place itself is high enough.
  final bool isAlreadyHigh;
  final num? elevationM;
  final num? neededM;

  /// Null when the place is already high, or nothing nearby is.
  final HighGroundTarget? target;
  final String note;
}

class HighGroundTarget {
  HighGroundTarget.fromJson(Map<String, dynamic> json)
    : distanceKm = json['distance_km'] as num,
      direction = json['direction'] as String,
      gainM = json['gain_m'] as num,
      elevationM = json['elevation_m'] as num,
      directionsUrl = json['directions_url'] as String;

  final num distanceKm;

  /// A compass direction, in words.
  final String direction;

  /// How much higher it is than the place.
  final num gainM;
  final num elevationM;

  /// A walking route, for a maps app.
  final String directionsUrl;
}
