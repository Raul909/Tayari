import 'dart:convert';

import 'package:shared_preferences/shared_preferences.dart';

import '../models/hazard_profile.dart';
import '../models/place.dart';

/// The last place checked and its profile, kept on the phone.
///
/// This app is meant for places where the signal comes and goes. Opening it to
/// a spinner — or an error — because the network dropped would hide a result
/// that was perfectly good an hour ago; so the last answer is shown at once,
/// with its age, and refreshed behind it.
class HazardCache {
  HazardCache(this._prefs);

  static const _placeKey = 'hazard_place';
  static const _profileKey = 'hazard_profile';

  final SharedPreferences _prefs;

  Place? get place => _read(_placeKey, Place.fromJson);

  HazardProfile? get profile => _read(_profileKey, HazardProfile.fromJson);

  Future<void> savePlace(Place place) => _prefs.setString(_placeKey, jsonEncode(place.toJson()));

  Future<void> saveProfile(HazardProfile profile) =>
      _prefs.setString(_profileKey, jsonEncode(profile.json));

  T? _read<T>(String key, T Function(Map<String, dynamic>) fromJson) {
    final saved = _prefs.getString(key);
    if (saved == null) return null;
    try {
      return fromJson(jsonDecode(saved) as Map<String, dynamic>);
    } catch (_) {
      return null;
    }
  }
}
