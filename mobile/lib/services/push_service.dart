import 'dart:async';

import 'package:dio/dio.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../models/place.dart';
import 'api/api_dio.dart';
import 'api/api_error.dart';

/// Risk-rise alerts on Android, through Firebase Cloud Messaging.
///
/// Off until the person turns it on (from "Your places"). Works without an
/// account: a guest's places are sent with the phone's token; signed in, the
/// account's saved places are used. The server checks those places every
/// maintenance round and sends one alert when a level rises to moderate or
/// above — the same rule as the website's notifications.
class PushService {
  PushService(this._prefs, {required this.isAvailable, required SessionToken token})
    : _dio = apiDio(receiveTimeout: const Duration(seconds: 30), token: token);

  static const _wantedKey = 'tayari.notify';

  final SharedPreferences _prefs;
  final Dio _dio;

  /// Whether Firebase started. Without it, the switch is hidden.
  final bool isAvailable;

  /// The places last sent to the server, to send them only when they change.
  String? _sent;

  bool get isWanted => _prefs.getBool(_wantedKey) ?? false;

  /// Ask for permission, get this phone's token and register the places.
  /// Returns a message for the person when it could not be switched on.
  Future<String?> enable(Iterable<Place> places) async {
    if (!isAvailable) return 'Notifications are not available on this phone.';
    final settings = await FirebaseMessaging.instance.requestPermission();
    if (settings.authorizationStatus == AuthorizationStatus.denied) {
      return 'Notifications are blocked. Allow them for Tayari in your phone settings.';
    }
    final token = await _phoneToken();
    if (token == null) return 'This phone could not register for notifications.';
    try {
      await _register(token, places);
    } on DioException catch (error) {
      return describeError(error, fallback: 'Could not switch notifications on. Try again.');
    }
    await _prefs.setBool(_wantedKey, true);
    return null;
  }

  Future<void> disable() async {
    await _prefs.setBool(_wantedKey, false);
    if (!isAvailable) return;
    final token = await _phoneToken();
    if (token == null) return;
    try {
      await _dio.post<void>('/push/fcm/unsubscribe', data: {'token': token});
    } catch (_) {
      // Offline: the server forgets the token when sends to it start failing.
    }
  }

  /// Keep the server's copy of the places in step with the phone.
  Future<void> sync(Iterable<Place> places) async {
    final keys = places.map((place) => place.key).join('|');
    if (!isAvailable || !isWanted || places.isEmpty || keys == _sent) return;
    final token = await _phoneToken();
    if (token == null) return;
    try {
      await _register(token, places);
    } catch (_) {
      // Offline: sent again the next time the places change, or at next start.
    }
  }

  /// Route notification taps to the place they are about, and keep the
  /// server's token current. [onForeground] shows an alert that arrives while
  /// the app is open (Android does not display those by itself).
  Future<void> listen({
    required Iterable<Place> Function() places,
    required void Function(Place place) openPlace,
    required void Function(String title, String body, Place? place) onForeground,
  }) async {
    if (!isAvailable) return;

    void open(RemoteMessage? message) {
      final place = message == null ? null : _placeOf(message);
      if (place != null) openPlace(place);
    }

    open(await FirebaseMessaging.instance.getInitialMessage());
    FirebaseMessaging.onMessageOpenedApp.listen(open);
    FirebaseMessaging.onMessage.listen((message) {
      final notification = message.notification;
      onForeground(notification?.title ?? 'Tayari', notification?.body ?? '', _placeOf(message));
    });
    // ignore: deprecated_member_use, see _phoneToken
    FirebaseMessaging.instance.onTokenRefresh.listen((token) {
      if (isWanted) _register(token, places()).ignore();
    });
  }

  Future<void> _register(String token, Iterable<Place> places) async {
    await _dio.post<void>(
      '/push/fcm/subscribe',
      data: {
        'token': token,
        'places': [for (final place in places) place.toRequest()],
      },
    );
    _sent = places.map((place) => place.key).join('|');
  }

  // The replacement, register(), hands out installation IDs instead of tokens.
  // The server stores and sends to tokens, so both must move together.
  // ignore: deprecated_member_use
  static Future<String?> _phoneToken() => FirebaseMessaging.instance.getToken();

  static Place? _placeOf(RemoteMessage message) {
    final data = message.data;
    final latitude = double.tryParse('${data['lat']}');
    final longitude = double.tryParse('${data['lon']}');
    if (latitude == null || longitude == null) return null;
    return Place(
      latitude: latitude,
      longitude: longitude,
      name: data['name']?.toString(),
      country: data['country']?.toString(),
      countryCode: data['country_code']?.toString(),
    );
  }
}
