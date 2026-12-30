import 'package:dio/dio.dart';

import '../../models/place.dart';
import '../../models/saved_place.dart';
import 'api_dio.dart';

/// What an account keeps so it follows someone to any device: their places and
/// their preferences. Only for callers who know someone is signed in.
class AccountApi {
  AccountApi(SessionToken token) : _dio = apiDio(token: token);

  final Dio _dio;

  Future<List<SavedPlace>> places() async {
    final response = await _dio.get<List<dynamic>>('/user/places');
    return [
      for (final place in response.data!)
        SavedPlace.fromJson(Map<String, dynamic>.from(place as Map)),
    ];
  }

  Future<SavedPlace> savePlace(Place place) async {
    final response = await _dio.post<Map<String, dynamic>>('/user/places', data: place.toRequest());
    return SavedPlace.fromJson(response.data!);
  }

  Future<void> removePlace(int id) => _dio.delete<void>('/user/places/$id');

  Future<void> updatePreferences({String? role, String? language}) =>
      _dio.put<void>('/user/me', data: {'preferred_role': ?role, 'preferred_language': ?language});
}
