import 'package:geolocator/geolocator.dart';

/// Why the phone's position is not to be had, in words for its owner.
class LocationUnavailable implements Exception {
  const LocationUnavailable(this.message);

  final String message;
}

/// Where the phone is, asking for permission first if need be. Throws
/// [LocationUnavailable] when location is off or was refused.
Future<Position> findPhone({LocationSettings? settings}) async {
  if (!await Geolocator.isLocationServiceEnabled()) {
    throw const LocationUnavailable(
      'Location is turned off. Turn it on, or search for your place.',
    );
  }
  var permission = await Geolocator.checkPermission();
  if (permission == LocationPermission.denied) {
    permission = await Geolocator.requestPermission();
  }
  if (permission == LocationPermission.denied || permission == LocationPermission.deniedForever) {
    throw const LocationUnavailable(
      'Location access was not allowed. Search for your place instead.',
    );
  }
  return Geolocator.getCurrentPosition(locationSettings: settings);
}
