import 'dart:async';
import 'dart:convert';

import 'package:dio/dio.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'api_client.dart';
import 'edge_fallback.dart';

/// A sign-in problem worth showing to the person, in plain words.
class AuthException implements Exception {
  const AuthException(this.message);
  final String message;

  @override
  String toString() => message;
}

/// The signed-in account, as Tayari's API describes it.
class TayariUser {
  const TayariUser({
    required this.id,
    this.email,
    this.displayName,
    this.preferredRole = 'general',
    this.preferredLanguage = 'en',
  });

  final String id;
  final String? email;
  final String? displayName;
  final String preferredRole;
  final String preferredLanguage;

  factory TayariUser.fromJson(Map<String, dynamic> json) => TayariUser(
        id: json['id'] as String,
        email: json['email'] as String?,
        displayName: json['display_name'] as String?,
        preferredRole: (json['preferred_role'] as String?) ?? 'general',
        preferredLanguage: (json['preferred_language'] as String?) ?? 'en',
      );

  Map<String, dynamic> toJson() => {
        'id': id,
        'email': email,
        'display_name': displayName,
        'preferred_role': preferredRole,
        'preferred_language': preferredLanguage,
      };
}

/// Sign-in against Tayari's own API (`/api/auth/*`).
///
/// It used to go through Supabase Auth; when that free project was paused,
/// every account and sign-in went with it. Accounts now live in Tayari's own
/// database next to everything else.
///
/// The session token is kept in SharedPreferences, so a signed-in person stays
/// signed in across restarts and while offline. It is confirmed with the server
/// in the background on start, and only an explicit "not signed in" (401)
/// clears it — no signal is not the same as being signed out.
class AuthService {
  /// Kept for the widgets that check it; sign-in no longer depends on a
  /// third-party SDK starting, so it is always available.
  static bool initialized = true;

  static const _storageKey = 'tayari.session';
  static SharedPreferences? _prefs;
  static String? _token;
  static TayariUser? _user;
  static final _changes = StreamController<TayariUser?>.broadcast();

  static final Dio _dio = () {
    final dio = Dio(BaseOptions(
      baseUrl: '${ApiClient.assetBaseUrl}/api',
      connectTimeout: const Duration(seconds: 10),
      receiveTimeout: const Duration(seconds: 20),
    ));
    dio.interceptors.add(EdgeFallback(dio));
    return dio;
  }();

  /// Restore a saved session. Call once from `main()` before the first frame.
  static void restore(SharedPreferences prefs) {
    _prefs = prefs;
    final raw = prefs.getString(_storageKey);
    if (raw == null) return;
    try {
      final saved = jsonDecode(raw) as Map<String, dynamic>;
      _token = saved['token'] as String?;
      _user = TayariUser.fromJson(saved['user'] as Map<String, dynamic>);
    } catch (_) {
      prefs.remove(_storageKey);
    }
  }

  /// The current user now, then every change (sign-in, sign-out).
  Stream<TayariUser?> get userChanges async* {
    yield _user;
    yield* _changes.stream;
  }

  TayariUser? get currentUser => _user;

  /// The session token, for API calls made as the signed-in user.
  String? get token => _token;

  /// A human label for the signed-in user: their name, otherwise their email.
  String? get displayLabel {
    final u = _user;
    if (u == null) return null;
    final name = u.displayName?.trim();
    return (name != null && name.isNotEmpty) ? name : u.email;
  }

  Future<void> signIn(String email, String password) async {
    final data = await _post('/auth/login', {'email': email.trim(), 'password': password});
    await _adopt(data);
  }

  /// Creates an account and signs it in. Returns true: there is no email
  /// confirmation step, so a session always exists afterwards.
  Future<bool> signUp(String email, String password, String? displayName,
      {String? role, String? language}) async {
    final name = displayName?.trim();
    final data = await _post('/auth/register', {
      'email': email.trim(),
      'password': password,
      if (name != null && name.isNotEmpty) 'display_name': name,
      'preferred_role': ?role,
      'preferred_language': ?language,
    });
    await _adopt(data);
    return true;
  }

  /// Emails a reset link when the server has email sending switched on;
  /// otherwise the server says so and that message is shown.
  Future<void> resetPassword(String email) async {
    await _post('/auth/forgot', {'email': email.trim()});
  }

  Future<void> signOut() async {
    final token = _token;
    await _clear();
    if (token == null) return;
    try {
      await _dio.post('/auth/logout', options: Options(headers: {'Authorization': 'Bearer $token'}));
    } catch (_) {
      // Signed out on this phone either way; the server session expires.
    }
  }

  /// Confirm the saved session is still valid. Safe to call offline.
  Future<void> refresh() async {
    final token = _token;
    if (token == null) return;
    try {
      final res = await _dio.get('/auth/session',
          options: Options(headers: {'Authorization': 'Bearer $token'}));
      final user = TayariUser.fromJson((res.data as Map<String, dynamic>)['user'] as Map<String, dynamic>);
      _user = user;
      await _persist();
      _changes.add(user);
    } on DioException catch (e) {
      if (e.response?.statusCode == 401) await _clear();
    }
  }

  Future<Map<String, dynamic>> _post(String path, Map<String, dynamic> body) async {
    try {
      final res = await _dio.post(path, data: body);
      return (res.data as Map<String, dynamic>?) ?? const {};
    } on DioException catch (e) {
      final data = e.response?.data;
      final detail = data is Map ? data['detail'] : null;
      if (detail is String && detail.isNotEmpty) throw AuthException(detail);
      if (detail is List) throw const AuthException('Check the details you entered.');
      if (e.response == null) {
        throw const AuthException('No connection. Check your internet and try again.');
      }
      throw const AuthException('Something went wrong. Please try again.');
    }
  }

  Future<void> _adopt(Map<String, dynamic> data) async {
    _token = data['token'] as String?;
    _user = TayariUser.fromJson(data['user'] as Map<String, dynamic>);
    await _persist();
    _changes.add(_user);
  }

  Future<void> _persist() async {
    final prefs = _prefs ?? await SharedPreferences.getInstance();
    if (_token == null || _user == null) {
      await prefs.remove(_storageKey);
    } else {
      await prefs.setString(_storageKey, jsonEncode({'token': _token, 'user': _user!.toJson()}));
    }
  }

  Future<void> _clear() async {
    _token = null;
    _user = null;
    await _persist();
    _changes.add(null);
  }
}
