import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:tayari_mobile/services/api/api_address.dart';
import 'package:tayari_mobile/services/api/api_error.dart';
import 'package:tayari_mobile/services/api/edge_fallback.dart';

import 'fake_server.dart';

void main() {
  group('what someone is told when a call fails', () {
    Future<String> told((int, Object?) Function(RequestOptions) answer) async {
      final dio = Dio(BaseOptions(baseUrl: 'https://api.test'))
        ..httpClientAdapter = FakeServer(answer);
      try {
        await dio.get<Object>('/places');
        return 'nothing';
      } catch (error) {
        return describeError(error, fallback: 'Could not save it.');
      }
    }

    test('the server\'s own words, when it gave any', () async {
      expect(await told((_) => (409, {'detail': 'Already saved.'})), 'Already saved.');
      expect(await told((_) => (500, {'detail': <Object>[]})), 'Could not save it.');
    });

    test('that they are offline, when no answer came', () async {
      expect(
        await told((request) => throw noSignal(request)),
        'No connection. Try again when you are online.',
      );
    });
  });

  group('when the edge network fails', () {
    late FakeServer server;

    Dio dioWhere((int, Object?) Function(RequestOptions) answer) {
      server = FakeServer(answer);
      final dio = Dio(BaseOptions(baseUrl: '$kEdgeBase/api'))..httpClientAdapter = server;
      return dio..interceptors.add(EdgeFallback(dio));
    }

    bool atEdge(RequestOptions request) => request.uri.toString().startsWith(kEdgeBase);

    test('the API is asked directly, once', () async {
      final dio = dioWhere((request) => atEdge(request) ? (429, null) : (200, {'ok': true}));
      final response = await dio.get<Map<String, dynamic>>('/basins');
      expect(response.data, {'ok': true});
      expect(server.requests.map((request) => '${request.uri}'), [
        '$kEdgeBase/api/basins',
        '$kDirectBase/api/basins',
      ]);
    });

    test('an answer from the API itself is final', () async {
      final dio = dioWhere((_) => (404, null));
      await expectLater(dio.get<Object>('/basins'), throwsA(isA<DioException>()));
      expect(server.requests, hasLength(1));
    });

    test('with no signal at all it gives up after both', () async {
      final dio = dioWhere((request) => throw noSignal(request));
      await expectLater(dio.get<Object>('/basins'), throwsA(isA<DioException>()));
      expect(server.requests, hasLength(2));
    });
  });
}
