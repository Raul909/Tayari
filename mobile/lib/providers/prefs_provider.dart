import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../models/tayari_user.dart';
import '../models/user_prefs.dart';
import '../services/api/account_api.dart';
import 'api_providers.dart';
import 'auth_provider.dart';
import 'storage_providers.dart';

/// The owner's on-device preferences. Changing role/language/home basin here
/// updates the UI immediately and persists to disk.
///
/// Signed in, role and language follow the account: signing in applies the
/// account's choices here, and changing them here updates the account, so the
/// phone and the website write advice for the same person.
final userPrefsProvider = StateNotifierProvider<UserPrefsNotifier, UserPrefs>((ref) {
  final notifier = UserPrefsNotifier(
    ref.watch(sharedPrefsProvider),
    ref.watch(accountApiProvider),
    () => ref.read(authServiceProvider).currentUser != null,
  );
  ref.listen(authUserProvider, (previous, next) {
    final user = next.valueOrNull;
    if (user != null && previous?.valueOrNull?.id != user.id) notifier.applyAccount(user);
  });
  return notifier;
});

class UserPrefsNotifier extends StateNotifier<UserPrefs> {
  UserPrefsNotifier(this._prefs, this._account, this._isSignedIn) : super(_load(_prefs));

  static const _roleKey = 'pref_role';
  static const _languageKey = 'pref_language';
  static const _homeBasinKey = 'pref_home_basin';

  final SharedPreferences _prefs;
  final AccountApi _account;
  final bool Function() _isSignedIn;

  static UserPrefs _load(SharedPreferences prefs) => UserPrefs(
    role: prefs.getString(_roleKey) ?? UserPrefs.defaults.role,
    language: canonicalLanguage(prefs.getString(_languageKey) ?? deviceLanguage()),
    homeBasinId: prefs.getString(_homeBasinKey),
  );

  Future<void> setRole(String role) async {
    if (role == state.role) return;
    state = state.copyWith(role: role);
    await _prefs.setString(_roleKey, role);
    _updateAccount(role: role);
  }

  Future<void> setLanguage(String language) async {
    if (language == state.language) return;
    state = state.copyWith(language: language);
    await _prefs.setString(_languageKey, language);
    _updateAccount(language: language);
  }

  Future<void> setHomeBasin(String? basinId) async {
    state = state.copyWith(homeBasinId: basinId, clearHome: basinId == null);
    if (basinId == null) {
      await _prefs.remove(_homeBasinKey);
    } else {
      await _prefs.setString(_homeBasinKey, basinId);
    }
  }

  /// Take the signed-in account's role and language.
  Future<void> applyAccount(TayariUser user) async {
    state = state.copyWith(
      role: user.preferredRole,
      language: canonicalLanguage(user.preferredLanguage),
    );
    await _prefs.setString(_roleKey, user.preferredRole);
    await _prefs.setString(_languageKey, user.preferredLanguage);
  }

  /// Best effort: offline, the phone keeps the choice and the next one syncs.
  void _updateAccount({String? role, String? language}) {
    if (_isSignedIn()) _account.updatePreferences(role: role, language: language).ignore();
  }
}
