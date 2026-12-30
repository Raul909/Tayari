import 'dart:convert';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../models/place.dart';
import '../models/risk_level.dart';
import '../models/saved_place.dart';
import '../models/tayari_user.dart';
import '../services/api/account_api.dart';
import '../services/hazard_cache.dart';
import 'api_providers.dart';
import 'auth_provider.dart';
import 'storage_providers.dart';

/// The last place checked, for showing at once when the app opens.
final hazardCacheProvider = Provider<HazardCache>(
  (ref) => HazardCache(ref.watch(sharedPrefsProvider)),
);

/// A place a notification asked to open. My area listens for it and the shell
/// switches to that tab.
final openPlaceRequestProvider = StateProvider<Place?>((ref) => null);

/// Saved places, the same way the website keeps them: on the phone for a
/// guest, in the account when signed in (with a copy on the phone so the list
/// shows offline). The first time someone signs in on this phone, the places
/// they saved as a guest are added to their account.
final savedPlacesProvider = StateNotifierProvider<SavedPlacesNotifier, List<SavedPlace>>((ref) {
  final notifier = SavedPlacesNotifier(
    ref.watch(sharedPrefsProvider),
    ref.watch(accountApiProvider),
  );
  ref.listen(
    authUserProvider,
    (_, next) => notifier.onUser(next.valueOrNull),
    fireImmediately: true,
  );
  return notifier;
});

class SavedPlacesNotifier extends StateNotifier<List<SavedPlace>> {
  SavedPlacesNotifier(this._prefs, this._account) : super(const []);

  static const maxPlaces = 25;
  static const _guestKey = 'tayari.places';
  static const _accountKey = 'tayari.places.account';

  final SharedPreferences _prefs;
  final AccountApi _account;
  String? _userId;

  bool get _isGuest => _userId == null;

  Future<void> onUser(TayariUser? user) async {
    if (user == null) {
      // Signed out: the account's copy leaves the phone.
      if (!_isGuest) await _prefs.remove(_accountKey);
      _userId = null;
      state = _read(_guestKey);
      return;
    }
    if (_userId == user.id) return;
    _userId = user.id;
    state = _read(_accountKey);
    try {
      await _moveGuestPlacesToAccount();
      await _show(await _account.places());
    } catch (_) {
      // Offline: keep showing the copy on the phone.
    }
  }

  bool isSaved(Place place) => _find(place) != null;

  Future<void> save(Place place) async {
    if (isSaved(place)) return;
    if (_isGuest) {
      final places = [...state, SavedPlace(place)];
      final extra = places.length - maxPlaces;
      await _show(extra > 0 ? places.sublist(extra) : places);
      return;
    }
    final saved = await _account.savePlace(place);
    await _show([...state.where((other) => other.id != saved.id), saved]);
  }

  Future<void> remove(Place place) async {
    final saved = _find(place);
    if (saved == null) return;
    if (!_isGuest && saved.id != null) await _account.removePlace(saved.id!);
    await _show([...state.where((other) => !other.place.isSameSpot(place))]);
  }

  Future<void> _moveGuestPlacesToAccount() async {
    final asGuest = _read(_guestKey);
    for (final saved in asGuest) {
      await _account.savePlace(saved.place);
    }
    if (asGuest.isNotEmpty) await _prefs.remove(_guestKey);
  }

  SavedPlace? _find(Place place) =>
      state.where((saved) => saved.place.isSameSpot(place)).firstOrNull;

  /// Show a list, and keep it on the phone.
  Future<void> _show(List<SavedPlace> places) async {
    state = places;
    await _prefs.setString(
      _isGuest ? _guestKey : _accountKey,
      jsonEncode([for (final saved in places) saved.toJson()]),
    );
  }

  List<SavedPlace> _read(String key) {
    try {
      return [
        for (final json in jsonDecode(_prefs.getString(key) ?? '[]') as List)
          SavedPlace.fromJson(json as Map<String, dynamic>),
      ];
    } catch (_) {
      return const [];
    }
  }
}

/// The current level at each saved place, by [Place.key]. Asked again whenever
/// the list of places changes.
final placeLevelsProvider = FutureProvider<Map<String, RiskLevel>>((ref) async {
  // The keys, not the list: the same places in a new list need no new request.
  ref.watch(savedPlacesProvider.select(_keysOf));
  final places = ref.read(savedPlacesProvider);
  if (places.isEmpty) return const {};
  final seen = ref.read(seenLevelsProvider.notifier);
  final levels = await ref.read(hazardApiProvider).levels(places.map((saved) => saved.place));
  await seen.addFirstSightings(levels);
  return levels;
});

String _keysOf(List<SavedPlace> places) => places.map((saved) => saved.place.key).join('|');

/// The level someone last saw at each place, by [Place.key], so a rise since
/// then can be marked.
final seenLevelsProvider = StateNotifierProvider<SeenLevelsNotifier, Map<String, RiskLevel>>(
  (ref) => SeenLevelsNotifier(ref.watch(sharedPrefsProvider)),
);

class SeenLevelsNotifier extends StateNotifier<Map<String, RiskLevel>> {
  SeenLevelsNotifier(this._prefs) : super(_read(_prefs));

  static const _storageKey = 'tayari.places.seen';

  final SharedPreferences _prefs;

  /// Someone opened a place and saw its level.
  Future<void> see(Place place, RiskLevel level) => _keep({...state, place.key: level});

  /// The first level shown for a place is what later ones are compared with.
  Future<void> addFirstSightings(Map<String, RiskLevel> levels) => _keep({...levels, ...state});

  Future<void> _keep(Map<String, RiskLevel> levels) async {
    state = levels;
    await _prefs.setString(
      _storageKey,
      jsonEncode({for (final entry in levels.entries) entry.key: entry.value.code}),
    );
  }

  static Map<String, RiskLevel> _read(SharedPreferences prefs) {
    try {
      final saved = jsonDecode(prefs.getString(_storageKey) ?? '{}') as Map<String, dynamic>;
      return {
        for (final entry in saved.entries) entry.key: RiskLevel.parse(entry.value as String?),
      };
    } catch (_) {
      return const {};
    }
  }
}
