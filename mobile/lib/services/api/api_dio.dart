import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart' show kReleaseMode;

import 'api_address.dart';
import 'edge_fallback.dart';

/// Reads the signed-in person's session token; null when signed out.
typedef SessionToken = String? Function();

/// An HTTP client for Tayari's API.
///
/// Given a [token], requests are made as the signed-in person when there is
/// one, and as a guest otherwise. Leave it out for anything that is the same
/// for everyone: the gateway shares those answers between phones.
Dio apiDio({
  Duration connectTimeout = const Duration(seconds: 15),
  Duration receiveTimeout = const Duration(seconds: 45),
  SessionToken? token,
}) {
  final dio = Dio(
    BaseOptions(
      baseUrl: '$serverAddress/api',
      connectTimeout: connectTimeout,
      receiveTimeout: receiveTimeout,
    ),
  );
  if (token != null) dio.interceptors.add(_SignIn(token));
  dio.interceptors.add(EdgeFallback(dio));
  // One line per request while developing. No headers or bodies: they carry
  // passwords, session tokens and what people wrote.
  if (!kReleaseMode) {
    dio.interceptors.add(
      LogInterceptor(request: false, requestHeader: false, responseHeader: false),
    );
  }
  return dio;
}

/// The header that makes a request as the holder of [token].
Map<String, String> bearer(String token) => {'Authorization': 'Bearer $token'};

class _SignIn extends Interceptor {
  _SignIn(this._token);

  final SessionToken _token;

  @override
  void onRequest(RequestOptions options, RequestInterceptorHandler handler) {
    final token = _token();
    if (token != null) options.headers.addAll(bearer(token));
    handler.next(options);
  }
}
