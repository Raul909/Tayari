import 'package:dio/dio.dart';

/// A problem worth showing to the person, in plain words.
class ApiException implements Exception {
  const ApiException(this.message);

  final String message;

  @override
  String toString() => message;
}

/// The server's own explanation of a failed call, when it gave one.
String? serverMessage(Object error) {
  final data = error is DioException ? error.response?.data : null;
  final detail = data is Map ? data['detail'] : null;
  return detail is String && detail.isNotEmpty ? detail : null;
}

/// No answer came back at all: the phone is offline, or the server is.
bool gotNoAnswer(Object error) => error is DioException && error.response == null;

/// What to tell someone when a call fails: the server's words if it gave any,
/// that they are offline if that is why, and otherwise [fallback].
String describeError(Object error, {required String fallback}) =>
    serverMessage(error) ??
    (gotNoAnswer(error) ? 'No connection. Try again when you are online.' : fallback);
