import 'dart:convert';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../services/account_api.dart';
import '../services/auth_service.dart';
import '../services/hazard_api.dart';
import 'auth_provider.dart';
import 'prefs_provider.dart';

/// A place someone keeps an eye on. [id] is the server's id for an account
/// place, or null for one kept only on this phone.
class SavedPlace {
  const SavedPlace(this.place, {this.id});
  final Place place;
  final int? id;

  String get key => '${place.latitude.toStringAsFixed(4)},${place.longitude.toStringAsFixed(4)}';

  Map<String, dynamic> toJson() => {'id': id, ...place.toJson()};

  factory SavedPlace.fromJson(Map<String, dynamic> j) => SavedPlace(
        Place(
          latitude: (j['latitude'] as num).toDouble(),
          longitude: (j['longitude'] as num).toDouble(),
          name: j['name'] as String?,
          country: j['country'] as String?,
          countryCode: (j['country_code'] ?? j['countryCode']) as String?,
        ),
        id: j['id'] is int ? j['id'] as int : null,
      );
}

/// Saved places, the same way the website keeps them: on the phone for a
/// guest, in the account when signed in (with a copy on the phone so the list
/// shows offline). The first time someone signs in on this phone, the places
/// they saved as a guest are added to their account.
final savedPlacesProvider =
    StateNotifierProvider<SavedPlacesNotifier, List<SavedPlace>>((ref) {
  final notifier = SavedPlacesNotifier(ref.watch(sharedPrefsProvider));
  ref.listen<AsyncValue<TayariUser?>>(
    authUserProvider,
    (_, next) => notifier.onUser(next.valueOrNull),
    fireImmediately: true,
  );
  return notifier;
});

class SavedPlacesNotifier extends StateNotifier<List<SavedPlace>> {
  SavedPlacesNotifier(this._prefs) : super(const []);

  static const _kGuest = 'tayari.places';
  static const _kAccount = 'tayari.places.account';
  static const maxPlaces = 25;

  final SharedPreferences _prefs;
  final _api = AccountApi();
  String? _userId;

  List<SavedPlace> _read(String key) {
    final raw = _prefs.getString(key);
    if (raw == null) return const [];
    try {
      return [
        for (final j in jsonDecode(raw) as List) SavedPlace.fromJson(Map<String, dynamic>.from(j as Map)),
      ];
    } catch (_) {
      return const [];
    }
  }

  Future<void> _write(String key, List<SavedPlace> list) =>
      _prefs.setString(key, jsonEncode([for (final p in list) p.toJson()]));

  Future<void> onUser(TayariUser? user) async {
    if (user == null) {
      // Signed out (or never signed in): the account's copy leaves the phone.
      if (_userId != null) await _prefs.remove(_kAccount);
      _userId = null;
      state = _read(_kGuest);
      return;
    }
    if (_userId == user.id) return;
    _userId = user.id;
    state = _read(_kAccount);
    try {
      final guest = _read(_kGuest);
      for (final p in guest) {
        await _api.savePlace(p.place);
      }
      if (guest.isNotEmpty) await _prefs.remove(_kGuest);
      await refresh();
    } catch (_) {
      // Offline: keep showing the cached account list.
    }
  }

  Future<void> refresh() async {
    if (_userId == null) return;
    final list = [for (final j in await _api.places()) SavedPlace.fromJson(j)];
    state = list;
    await _write(_kAccount, list);
  }

  bool isSaved(Place place) => state.any((p) => _same(p.place, place));

  static bool _same(Place a, Place b) =>
      a.latitude.toStringAsFixed(4) == b.latitude.toStringAsFixed(4) &&
      a.longitude.toStringAsFixed(4) == b.longitude.toStringAsFixed(4);

  Future<void> save(Place place) async {
    if (isSaved(place)) return;
    if (_userId == null) {
      final next = [...state, SavedPlace(place)];
      state = next.length > maxPlaces ? next.sublist(next.length - maxPlaces) : next;
      await _write(_kGuest, state);
      return;
    }
    final row = SavedPlace.fromJson(await _api.savePlace(place));
    state = [...state.where((p) => p.id != row.id), row];
    await _write(_kAccount, state);
  }

  Future<void> remove(Place place) async {
    final match = state.where((p) => _same(p.place, place)).toList();
    if (match.isEmpty) return;
    if (_userId == null) {
      state = state.where((p) => !_same(p.place, place)).toList();
      await _write(_kGuest, state);
      return;
    }
    if (match.first.id != null) await _api.removePlace(match.first.id!);
    state = state.where((p) => !_same(p.place, place)).toList();
    await _write(_kAccount, state);
  }
}
