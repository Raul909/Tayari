import 'dart:async';
import 'dart:convert';

import 'package:dio/dio.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../models/tayari_user.dart';
import 'api/api_dio.dart';
import 'api/api_error.dart';

typedef _Session = ({String token, TayariUser user});

/// Sign-in against Tayari's own API (`/api/auth/*`).
///
/// The session is kept on the phone, so a signed-in person stays signed in
/// across restarts and while offline. [refresh] confirms it with the server,
/// and only an explicit "not signed in" (401) clears it — no signal is not the
/// same as being signed out.
class AuthService {
  AuthService(this._prefs) : _session = _read(_prefs);

  static const _storageKey = 'tayari.session';

  final SharedPreferences _prefs;
  final Dio _dio = apiDio(
    connectTimeout: const Duration(seconds: 10),
    receiveTimeout: const Duration(seconds: 20),
  );
  final _changes = StreamController<TayariUser?>.broadcast();
  _Session? _session;

  /// The current user now, then every change (sign-in, sign-out).
  Stream<TayariUser?> get userChanges async* {
    yield currentUser;
    yield* _changes.stream;
  }

  TayariUser? get currentUser => _session?.user;

  /// The session token, for API calls made as the signed-in user.
  String? get token => _session?.token;

  Future<void> signIn(String email, String password) =>
      _startSession('/auth/login', {'email': email, 'password': password});

  /// Creates an account and signs it in.
  Future<void> signUp(
    String email,
    String password, {
    required String displayName,
    required String role,
    required String language,
  }) => _startSession('/auth/register', {
    'email': email,
    'password': password,
    if (displayName.isNotEmpty) 'display_name': displayName,
    'preferred_role': role,
    'preferred_language': language,
  });

  /// Emails a reset link when the server has email sending switched on;
  /// otherwise the server says so and that message is shown.
  Future<void> resetPassword(String email) => _post('/auth/forgot', {'email': email});

  Future<void> signOut() async {
    final token = this.token;
    await _keep(null);
    if (token == null) return;
    try {
      await _dio.post<void>('/auth/logout', options: Options(headers: bearer(token)));
    } catch (_) {
      // Signed out on this phone either way; the server session expires.
    }
  }

  /// Confirm the saved session is still valid. Safe to call offline.
  Future<void> refresh() async {
    final token = this.token;
    if (token == null) return;
    try {
      final response = await _dio.get<Map<String, dynamic>>(
        '/auth/session',
        options: Options(headers: bearer(token)),
      );
      // Not if they signed out, or in as someone else, in the meantime.
      if (this.token == token) await _keep((token: token, user: _userIn(response.data!)));
    } on DioException catch (error) {
      if (error.response?.statusCode == 401 && this.token == token) await _keep(null);
    }
  }

  Future<void> _startSession(String path, Map<String, dynamic> body) async {
    final data = await _post(path, body);
    await _keep((token: data['token'] as String, user: _userIn(data)));
  }

  Future<Map<String, dynamic>> _post(String path, Map<String, dynamic> body) async {
    try {
      final response = await _dio.post<Map<String, dynamic>>(path, data: body);
      return response.data ?? const {};
    } on DioException catch (error) {
      throw ApiException(_explain(error));
    }
  }

  static String _explain(DioException error) {
    final fromServer = serverMessage(error);
    if (fromServer != null) return fromServer;
    if (gotNoAnswer(error)) return 'No connection. Check your internet and try again.';
    // 422: the server names each field it could not read, for developers.
    if (error.response?.statusCode == 422) return 'Check the details you entered.';
    return 'Something went wrong. Please try again.';
  }

  /// Remember a session, or forget it, and tell everyone listening.
  Future<void> _keep(_Session? session) async {
    _session = session;
    if (session == null) {
      await _prefs.remove(_storageKey);
    } else {
      await _prefs.setString(
        _storageKey,
        jsonEncode({'token': session.token, 'user': session.user.toJson()}),
      );
    }
    _changes.add(session?.user);
  }

  static _Session? _read(SharedPreferences prefs) {
    final saved = prefs.getString(_storageKey);
    if (saved == null) return null;
    try {
      final json = jsonDecode(saved) as Map<String, dynamic>;
      return (token: json['token'] as String, user: _userIn(json));
    } catch (_) {
      return null; // Unreadable: signed out, and replaced at the next sign-in.
    }
  }

  static TayariUser _userIn(Map<String, dynamic> json) =>
      TayariUser.fromJson(json['user'] as Map<String, dynamic>);
}
