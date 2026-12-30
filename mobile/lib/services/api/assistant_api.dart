import 'package:dio/dio.dart';

import '../../models/chat_turn.dart';
import '../../models/place.dart';
import 'api_dio.dart';

/// A turn the server remembers, and the place it was about.
typedef RememberedTurn = ({String context, ChatTurn turn});

/// Questions about a place. Anyone can ask; the server remembers the
/// conversation, and the person's situation, for those signed in.
class AssistantApi {
  AssistantApi(SessionToken token) : _dio = apiDio(token: token);

  final Dio _dio;

  /// Ask about a place. [recent] is the conversation so far, for a guest: the
  /// server has nothing of theirs to go on.
  Future<ChatTurn> ask(String message, Place place, {List<ChatTurn> recent = const []}) async {
    final response = await _dio.post<Map<String, dynamic>>(
      '/assistant',
      data: {
        'latitude': place.latitude,
        'longitude': place.longitude,
        'place_name': place.name,
        'country': place.country,
        'country_code': place.shortCountryCode,
        'message': message,
        'session_messages': [for (final turn in recent) turnToJson(turn)],
      },
    );
    return ChatTurn.fromTayari(response.data!['reply'] as String? ?? '');
  }

  Future<List<RememberedTurn>> memory() async {
    final response = await _dio.get<List<dynamic>>('/assistant/memory');
    return [
      for (final row in response.data!) rememberedTurn(Map<String, dynamic>.from(row as Map)),
    ];
  }

  Future<void> clearMemory() => _dio.delete<void>('/assistant/memory');

  /// Move a guest's conversation into the account.
  Future<void> importMemory(List<ChatTurn> turns, Place place) => _dio.post<void>(
    '/assistant/memory/import',
    data: {
      'messages': [for (final turn in turns.take(20)) turnToJson(turn)],
      'latitude': place.latitude,
      'longitude': place.longitude,
    },
  );
}

RememberedTurn rememberedTurn(Map<String, dynamic> json) {
  final content = json['content'] as String;
  return (
    context: json['context'] as String? ?? '',
    turn: json['role'] == 'user' ? ChatTurn.fromUser(content) : ChatTurn.fromTayari(content),
  );
}

Map<String, String> turnToJson(ChatTurn turn) => {
  'role': turn.isUser ? 'user' : 'assistant',
  'content': turn.content,
};
