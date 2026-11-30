import 'dart:async';

import 'package:dio/dio.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'account_api.dart';
import 'api_client.dart';
import 'auth_service.dart';
import 'edge_fallback.dart';
import 'hazard_api.dart';

/// A place a notification asked to open. My area listens for it and the shell
/// switches to that tab.
final openPlaceRequestProvider = StateProvider<Place?>((ref) => null);

/// Risk-rise alerts on Android, through Firebase Cloud Messaging.
///
/// Off until the person turns it on (from "Your places"). Works without an
/// account: a guest's places are sent with the phone's token; signed in, the
/// account's saved places are used. The server checks those places every
/// maintenance round and sends one alert when a level rises to moderate or
/// above — the same rule as the website's notifications.
class PushService {
  /// Set by main() when Firebase started. Without it, the switch is hidden.
  static bool available = false;

  static const _kWanted = 'tayari.notify';

  static final Dio _dio = () {
    final dio = Dio(BaseOptions(
      baseUrl: '${ApiClient.assetBaseUrl}/api',
      connectTimeout: const Duration(seconds: 15),
      receiveTimeout: const Duration(seconds: 30),
    ));
    dio.interceptors.add(EdgeFallback(dio));
    return dio;
  }();

  static Options get _auth {
    final token = AuthService().token;
    return Options(headers: token == null ? null : {'Authorization': 'Bearer $token'});
  }

  static bool wanted(SharedPreferences prefs) => prefs.getBool(_kWanted) ?? false;

  /// Ask for permission, get this phone's token and register the places.
  /// Returns a message for the person when it could not be switched on.
  static Future<String?> enable(SharedPreferences prefs, List<Place> places) async {
    if (!available) return 'Notifications are not available on this phone.';
    final settings = await FirebaseMessaging.instance.requestPermission();
    if (settings.authorizationStatus == AuthorizationStatus.denied) {
      return 'Notifications are blocked. Allow them for Tayari in your phone settings.';
    }
    final token = await FirebaseMessaging.instance.getToken();
    if (token == null) return 'This phone could not register for notifications.';
    try {
      await _register(token, places);
    } on DioException catch (e) {
      return AccountApi.describe(e, fallback: 'Could not switch notifications on. Try again.');
    }
    await prefs.setBool(_kWanted, true);
    return null;
  }

  static Future<void> disable(SharedPreferences prefs) async {
    await prefs.setBool(_kWanted, false);
    if (!available) return;
    final token = await FirebaseMessaging.instance.getToken();
    if (token == null) return;
    try {
      await _dio.post('/push/fcm/unsubscribe', data: {'token': token});
    } catch (_) {
      // Offline: the server forgets the token when sends to it start failing.
    }
  }

  /// Keep the server's copy of the places in step with the phone.
  static Future<void> sync(SharedPreferences prefs, List<Place> places) async {
    if (!available || !wanted(prefs)) return;
    final token = await FirebaseMessaging.instance.getToken();
    if (token != null) await _register(token, places).catchError((_) {});
  }

  static Future<void> _register(String token, List<Place> places) async {
    await _dio.post(
      '/push/fcm/subscribe',
      options: _auth,
      data: {
        'token': token,
        'places': [for (final p in places) AccountApi.placeBody(p)],
      },
    );
  }

  /// Route notification taps to the place they are about, and keep the
  /// server's token current. [onForeground] shows an alert that arrives while
  /// the app is open (Android does not display those by itself).
  static Future<void> listen({
    required SharedPreferences prefs,
    required List<Place> Function() places,
    required void Function(Place place) openPlace,
    required void Function(String title, String body, Place? place) onForeground,
  }) async {
    if (!available) return;
    final initial = await FirebaseMessaging.instance.getInitialMessage();
    if (initial != null) {
      final place = _placeOf(initial);
      if (place != null) openPlace(place);
    }
    FirebaseMessaging.onMessageOpenedApp.listen((m) {
      final place = _placeOf(m);
      if (place != null) openPlace(place);
    });
    FirebaseMessaging.onMessage.listen((m) {
      onForeground(m.notification?.title ?? 'Tayari', m.notification?.body ?? '', _placeOf(m));
    });
    FirebaseMessaging.instance.onTokenRefresh.listen((token) {
      if (wanted(prefs)) _register(token, places()).catchError((_) {});
    });
  }

  static Place? _placeOf(RemoteMessage m) {
    final lat = double.tryParse(m.data['lat']?.toString() ?? '');
    final lon = double.tryParse(m.data['lon']?.toString() ?? '');
    if (lat == null || lon == null) return null;
    return Place(
      latitude: lat,
      longitude: lon,
      name: m.data['name']?.toString(),
      country: m.data['country']?.toString(),
      countryCode: m.data['country_code']?.toString(),
    );
  }
}
