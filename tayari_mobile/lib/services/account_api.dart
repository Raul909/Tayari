import 'package:dio/dio.dart';

import 'api_client.dart';
import 'auth_service.dart';
import 'edge_fallback.dart';
import 'hazard_api.dart';

/// The personal side of Tayari's API: saved places, the assistant and its
/// memory, account preferences, place levels and higher ground — the same
/// endpoints the website uses. Calls are made as the signed-in user when there
/// is one, and as a guest otherwise; nothing here requires an account except
/// the account-only routes, which callers only use when signed in.
class AccountApi {
  static final Dio _dio = () {
    final dio = Dio(BaseOptions(
      baseUrl: '${ApiClient.assetBaseUrl}/api',
      connectTimeout: const Duration(seconds: 15),
      receiveTimeout: const Duration(seconds: 45),
    ));
    dio.interceptors.add(EdgeFallback(dio));
    return dio;
  }();

  Options get _auth {
    final token = AuthService().token;
    return Options(headers: token == null ? null : {'Authorization': 'Bearer $token'});
  }

  static Map<String, dynamic> placeBody(Place p) => {
        'latitude': double.parse(p.latitude.toStringAsFixed(4)),
        'longitude': double.parse(p.longitude.toStringAsFixed(4)),
        'name': p.name ?? '${p.latitude.toStringAsFixed(3)}, ${p.longitude.toStringAsFixed(3)}',
        'country': p.country,
        'country_code': (p.countryCode == null || p.countryCode!.isEmpty)
            ? null
            : p.countryCode!.substring(0, p.countryCode!.length.clamp(0, 2)),
      };

  // ── Saved places (account) ─────────────────────────────────────────────

  Future<List<Map<String, dynamic>>> places() async {
    final res = await _dio.get('/user/places', options: _auth);
    return [for (final p in res.data as List) Map<String, dynamic>.from(p as Map)];
  }

  Future<Map<String, dynamic>> savePlace(Place p) async {
    final res = await _dio.post('/user/places', data: placeBody(p), options: _auth);
    return Map<String, dynamic>.from(res.data as Map);
  }

  Future<void> removePlace(int id) => _dio.delete('/user/places/$id', options: _auth);

  // ── Levels at a list of places (anyone) ────────────────────────────────

  Future<List<Map<String, dynamic>>> statuses(List<Place> places) async {
    final res = await _dio.post('/places/status', data: {
      'places': [for (final p in places) placeBody(p)],
    });
    return [for (final r in res.data as List) Map<String, dynamic>.from(r as Map)];
  }

  // ── Assistant (anyone; remembered for signed-in users) ─────────────────

  Future<Map<String, dynamic>> ask({
    required Place place,
    required String message,
    String? hazard,
    List<Map<String, String>> sessionMessages = const [],
  }) async {
    final res = await _dio.post('/assistant', options: _auth, data: {
      ...{
        'latitude': place.latitude,
        'longitude': place.longitude,
        'place_name': place.name,
        'country': place.country,
        'country_code': placeBody(place)['country_code'],
      },
      'hazard': ?hazard,
      'message': message,
      'session_messages': sessionMessages,
    });
    return Map<String, dynamic>.from(res.data as Map);
  }

  Future<List<Map<String, dynamic>>> memory() async {
    final res = await _dio.get('/assistant/memory', options: _auth);
    return [for (final m in res.data as List) Map<String, dynamic>.from(m as Map)];
  }

  Future<void> clearMemory() => _dio.delete('/assistant/memory', options: _auth);

  Future<void> importMemory(List<Map<String, String>> messages, Place place) =>
      _dio.post('/assistant/memory/import', options: _auth, data: {
        'messages': messages.take(20).toList(),
        'latitude': place.latitude,
        'longitude': place.longitude,
      });

  // ── Account preferences ────────────────────────────────────────────────

  Future<void> updateProfile({String? role, String? language}) =>
      _dio.put('/user/me', options: _auth, data: {
        'preferred_role': ?role,
        'preferred_language': ?language,
      });

  // ── Higher ground (anyone) ─────────────────────────────────────────────

  Future<Map<String, dynamic>> highGround(Place place, String hazard) async {
    final res = await _dio.get('/places/high-ground', queryParameters: {
      'lat': place.latitude.toStringAsFixed(4),
      'lon': place.longitude.toStringAsFixed(4),
      'hazard': hazard,
    });
    return Map<String, dynamic>.from(res.data as Map);
  }

  /// The server's own message for a failed call, when it gave one.
  static String describe(Object e, {String fallback = 'Something went wrong. Try again.'}) {
    if (e is DioException) {
      final data = e.response?.data;
      final detail = data is Map ? data['detail'] : null;
      if (detail is String && detail.isNotEmpty) return detail;
      if (e.response == null) return 'No connection. Try again when you are online.';
    }
    return fallback;
  }
}
