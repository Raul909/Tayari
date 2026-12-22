import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../models/user_prefs.dart';
import '../services/account_api.dart';
import '../services/auth_service.dart';
import 'auth_provider.dart';

/// Holds the SharedPreferences instance. Overridden in main() once the async
/// `SharedPreferences.getInstance()` has resolved, so the rest of the app can
/// read the owner's saved choices synchronously.
final sharedPrefsProvider = Provider<SharedPreferences>(
  (ref) => throw UnimplementedError(
    'sharedPrefsProvider must be overridden in main()',
  ),
);

/// The owner's on-device preferences. Changing role/language/home basin here
/// updates the UI immediately and persists to disk.
///
/// Signed in, role and language follow the account: signing in applies the
/// account's choices here, and changing them here updates the account, so the
/// phone and the website write advice for the same person.
final userPrefsProvider =
    StateNotifierProvider<UserPrefsNotifier, UserPrefs>((ref) {
  final notifier = UserPrefsNotifier(ref.watch(sharedPrefsProvider));
  ref.listen<AsyncValue<TayariUser?>>(authUserProvider, (previous, next) {
    final before = previous?.valueOrNull;
    final user = next.valueOrNull;
    if (user != null && before?.id != user.id) notifier.applyAccount(user);
  });
  return notifier;
});

class UserPrefsNotifier extends StateNotifier<UserPrefs> {
  final SharedPreferences _prefs;

  static const _kRole = 'pref_role';
  static const _kLang = 'pref_language';
  static const _kHome = 'pref_home_basin';

  UserPrefsNotifier(this._prefs) : super(_load(_prefs));

  static UserPrefs _load(SharedPreferences p) => UserPrefs(
        role: p.getString(_kRole) ?? UserPrefs.defaults.role,
        language: canonicalLanguage(p.getString(_kLang) ?? deviceLanguage()),
        homeBasinId: p.getString(_kHome),
      );

  Future<void> setRole(String role) async {
    if (role == state.role) return;
    state = state.copyWith(role: role);
    await _prefs.setString(_kRole, role);
    _pushToAccount(role: role);
  }

  Future<void> setLanguage(String language) async {
    if (language == state.language) return;
    state = state.copyWith(language: language);
    await _prefs.setString(_kLang, language);
    _pushToAccount(language: language);
  }

  /// Take the signed-in account's role and language.
  Future<void> applyAccount(TayariUser user) async {
    state = state.copyWith(role: user.preferredRole, language: canonicalLanguage(user.preferredLanguage));
    await _prefs.setString(_kRole, user.preferredRole);
    await _prefs.setString(_kLang, user.preferredLanguage);
  }

  void _pushToAccount({String? role, String? language}) {
    if (AuthService().currentUser == null) return;
    // Best effort: offline, the phone keeps the choice and the next change syncs.
    AccountApi().updateProfile(role: role, language: language).ignore();
  }

  Future<void> setHomeBasin(String? basinId) async {
    state = state.copyWith(homeBasinId: basinId, clearHome: basinId == null);
    if (basinId == null) {
      await _prefs.remove(_kHome);
    } else {
      await _prefs.setString(_kHome, basinId);
    }
  }
}
