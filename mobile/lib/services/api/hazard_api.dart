import 'dart:typed_data';

import 'package:dio/dio.dart';

import '../../models/advice.dart';
import '../../models/hazard_profile.dart';
import '../../models/high_ground.dart';
import '../../models/place.dart';
import '../../models/risk_level.dart';
import 'api_address.dart';
import 'api_dio.dart';

/// What threatens a place, and what to do about it — the same endpoints the
/// web dashboard uses, so a place reads the same on a phone as on a laptop.
///
/// The answers are the same for everyone, so requests are never signed in.
class HazardApi {
  /// The long timeouts are on purpose: a place nobody has asked about yet
  /// gathers seven live feeds before it can answer.
  final Dio _dio = apiDio(connectTimeout: const Duration(seconds: 20));

  /// Every hazard at a place.
  Future<HazardProfile> profile(Place place) async {
    final response = await _dio.get<Map<String, dynamic>>('/hazards', queryParameters: place.query);
    return HazardProfile.fromJson(response.data!);
  }

  /// Plain-language advice for one hazard, in one language, for one role.
  Future<Advice> advice(
    String hazard,
    Place place, {
    required String role,
    required String language,
  }) async {
    final response = await _dio.get<Map<String, dynamic>>(
      '/hazards/$hazard/advisory',
      queryParameters: {...place.query, 'role': role, 'language': language},
    );
    return Advice.fromJson(response.data!);
  }

  /// One line of advice read aloud, as an MP3. [url] is from its clips.
  Future<Uint8List> clip(String url) async {
    final response = await _dio.get<List<int>>(
      '$serverAddress$url',
      options: Options(responseType: ResponseType.bytes),
    );
    return Uint8List.fromList(response.data!);
  }

  /// Search for a place by name.
  Future<List<Place>> search(String query) async {
    final response = await _dio.get<List<dynamic>>(
      '/places/search',
      queryParameters: {'q': query, 'count': 6},
    );
    return [
      for (final place in response.data!) Place.fromJson(Map<String, dynamic>.from(place as Map)),
    ];
  }

  /// The current level at each place, by [Place.key]. A place that could not
  /// be assessed is left out.
  Future<Map<String, RiskLevel>> levels(Iterable<Place> places) async {
    final response = await _dio.post<List<dynamic>>(
      '/places/status',
      data: {
        'places': [for (final place in places) place.toRequest()],
      },
    );
    return {
      for (final row in response.data!.cast<Map<String, dynamic>>())
        row['id'] as String: ?RiskLevel.tryParse(row['level'] as String?),
    };
  }

  /// The nearest ground that is safe from a flood or a tsunami.
  Future<HighGround> highGround(Place place, String hazard) async {
    final response = await _dio.get<Map<String, dynamic>>(
      '/places/high-ground',
      queryParameters: {
        'lat': place.latitude.toStringAsFixed(4),
        'lon': place.longitude.toStringAsFixed(4),
        'hazard': hazard,
      },
    );
    return HighGround.fromJson(response.data!);
  }

  /// Why a place could not be checked, for someone who is not a developer.
  static String describeError(Object error) {
    if (error is DioException) {
      switch (error.type) {
        case DioExceptionType.connectionTimeout:
        case DioExceptionType.receiveTimeout:
          return 'The server is taking a while to wake up. Try again in a moment.';
        case DioExceptionType.connectionError:
          return 'No connection. Showing the last result saved on this phone.';
        default:
          if (const [502, 503].contains(error.response?.statusCode)) {
            return 'The hazard data feeds are not responding. Try again shortly.';
          }
      }
    }
    return 'Could not check this place. Try again.';
  }
}
