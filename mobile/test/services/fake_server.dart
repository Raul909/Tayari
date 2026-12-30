import 'dart:convert';
import 'dart:typed_data';

import 'package:dio/dio.dart';

/// Answers a client's requests in a test, without a network.
class FakeServer implements HttpClientAdapter {
  FakeServer(this._answer);

  /// Returns a status and a JSON body, or throws to be unreachable.
  final (int, Object?) Function(RequestOptions request) _answer;

  final requests = <RequestOptions>[];

  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? requestStream,
    Future<void>? cancelFuture,
  ) async {
    requests.add(options);
    final (status, body) = _answer(options);
    return ResponseBody.fromString(
      jsonEncode(body),
      status,
      headers: {
        Headers.contentTypeHeader: [Headers.jsonContentType],
      },
    );
  }

  @override
  void close({bool force = false}) {}
}

/// What Dio throws when there is no signal.
DioException noSignal(RequestOptions request) =>
    DioException.connectionError(requestOptions: request, reason: 'no signal');
