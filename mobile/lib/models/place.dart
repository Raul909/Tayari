import 'dart:math' show min;

/// A place someone has chosen to check.
class Place {
  const Place({
    required this.latitude,
    required this.longitude,
    this.name,
    this.admin1,
    this.country,
    this.countryCode,
  });

  factory Place.fromJson(Map<String, dynamic> json) => Place(
    latitude: (json['latitude'] as num).toDouble(),
    longitude: (json['longitude'] as num).toDouble(),
    name: json['name'] as String?,
    admin1: json['admin1'] as String?,
    country: json['country'] as String?,
    countryCode: json['country_code'] as String?,
  );

  final double latitude;
  final double longitude;
  final String? name;

  /// The region: a state, province or county.
  final String? admin1;
  final String? country;
  final String? countryCode;

  /// Which spot this is, to about ten metres: "6.21,31.56". The server names a
  /// place the same way, so its answers can be matched to places on the phone.
  String get key => '${_round(latitude)},${_round(longitude)}';

  bool isSameSpot(Place other) => key == other.key;

  /// "Nairobi, Kenya", without the "Kathmandu, Kathmandu" duplication that
  /// geocoders produce, falling back to coordinates.
  String get label {
    final parts = <String>[];
    for (final part in [name, admin1, country]) {
      if (part != null && part.isNotEmpty && !parts.contains(part)) parts.add(part);
    }
    return parts.isEmpty ? _coordinates : parts.join(', ');
  }

  /// Merge in the server's resolved name, keeping anything we already had.
  Place withServerLocation(Map<String, dynamic>? location) {
    if (location == null) return this;
    return Place(
      latitude: latitude,
      longitude: longitude,
      name: name ?? location['name'] as String?,
      admin1: admin1 ?? location['admin1'] as String?,
      country: country ?? location['country'] as String?,
      countryCode: countryCode ?? location['country_code'] as String?,
    );
  }

  /// As kept on the phone.
  Map<String, dynamic> toJson() => {
    'latitude': latitude,
    'longitude': longitude,
    'name': ?name,
    'admin1': ?admin1,
    'country': ?country,
    'country_code': ?countryCode,
  };

  /// As the parameters of a hazard request.
  Map<String, dynamic> get query => {
    'lat': latitude,
    'lon': longitude,
    'name': ?name,
    'country': ?country,
    'country_code': ?countryCode,
  };

  /// As the body of a request that saves or lists places, which needs a name.
  Map<String, dynamic> toRequest() => {
    'latitude': _round(latitude),
    'longitude': _round(longitude),
    'name': name ?? _coordinates,
    'country': country,
    'country_code': shortCountryCode,
  };

  /// The two-letter country code, or null when there is none.
  String? get shortCountryCode {
    final code = countryCode ?? '';
    return code.isEmpty ? null : code.substring(0, min(2, code.length));
  }

  String get _coordinates => '${latitude.toStringAsFixed(3)}, ${longitude.toStringAsFixed(3)}';

  static double _round(double degrees) => double.parse(degrees.toStringAsFixed(4));
}
