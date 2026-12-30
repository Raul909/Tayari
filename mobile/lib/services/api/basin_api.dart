import 'package:dio/dio.dart';

import '../../models/basin.dart';
import '../../models/chat_turn.dart';
import 'api_dio.dart';

/// The monitored river basins: their list, forecasts, and questions about the
/// advice in a forecast.
class BasinApi {
  final Dio _dio = apiDio(
    connectTimeout: const Duration(seconds: 10),
    receiveTimeout: const Duration(seconds: 10),
  );

  Future<List<Basin>> basins() async {
    final response = await _dio.get<List<dynamic>>('/basins');
    return [
      for (final basin in response.data!) Basin.fromJson(Map<String, dynamic>.from(basin as Map)),
    ];
  }

  /// ForecastResponse in the backend: risk, impact, discharge and advisory.
  Future<Map<String, dynamic>> forecast(
    String basinId, {
    required String role,
    required String language,
  }) async {
    final response = await _dio.get<Map<String, dynamic>>(
      '/forecasts/$basinId',
      queryParameters: {'role': role, 'language': language},
    );
    return response.data!;
  }

  /// Ask about a basin's advice. The server allows a few questions in one
  /// conversation, and says how many [remaining] there are.
  Future<({ChatTurn reply, int? remaining})> ask(
    String basinId,
    String question, {
    required String role,
    required String language,
    required List<ChatTurn> earlier,
  }) async {
    final response = await _dio.post<Map<String, dynamic>>(
      '/chat/$basinId',
      data: {
        'message': question,
        'role': role,
        'language': language,
        'session_messages': [
          for (final turn in earlier)
            {'role': turn.isUser ? 'user' : 'ai', 'content': turn.content},
        ],
      },
    );
    final data = response.data!;
    return (
      reply: ChatTurn.fromTayari((data['reply'] as String? ?? '').trim()),
      remaining: (data['messages_remaining'] as num?)?.toInt(),
    );
  }
}
