import 'dart:convert';

import 'package:shared_preferences/shared_preferences.dart';

import '../models/chat_turn.dart';
import '../models/place.dart';
import 'api/assistant_api.dart';

/// Past conversations about each place. The server keeps them for someone
/// signed in; a guest's stay on this phone, and move into the account at
/// sign-in.
class AssistantHistory {
  AssistantHistory(this._prefs, this._api);

  static const _storageKey = 'tayari.assistant';
  static const _longest = 20;

  final SharedPreferences _prefs;
  final AssistantApi _api;

  List<ChatTurn> onPhone(Place place) => _about(place, _read());

  Future<List<ChatTurn>> inAccount(Place place) async {
    final asGuest = _read();
    if (asGuest.isNotEmpty) {
      await _api.importMemory([for (final row in asGuest) row.turn], place);
      await _prefs.remove(_storageKey);
    }
    return _about(place, await _api.memory());
  }

  /// Keep a guest's conversation about a place on the phone.
  Future<void> keepOnPhone(Place place, List<ChatTurn> turns) {
    final context = _contextOf(place);
    final rows = [
      ..._read().where((row) => row.context != context),
      for (final turn in turns) (context: context, turn: turn),
    ];
    return _write(rows.length > _longest ? rows.sublist(rows.length - _longest) : rows);
  }

  Future<void> forgetOnPhone(Place place) => keepOnPhone(place, const []);

  Future<void> forgetInAccount() => _api.clearMemory();

  /// A conversation belongs to an area of about a kilometre, named as the
  /// server names it.
  static String _contextOf(Place place) =>
      'loc:${place.latitude.toStringAsFixed(2)},${place.longitude.toStringAsFixed(2)}';

  static List<ChatTurn> _about(Place place, List<RememberedTurn> rows) => [
    for (final row in rows)
      if (row.context == _contextOf(place)) row.turn,
  ];

  List<RememberedTurn> _read() {
    try {
      return [
        for (final row in jsonDecode(_prefs.getString(_storageKey) ?? '[]') as List)
          rememberedTurn(row as Map<String, dynamic>),
      ];
    } catch (_) {
      return [];
    }
  }

  Future<void> _write(List<RememberedTurn> rows) => _prefs.setString(
    _storageKey,
    jsonEncode([
      for (final row in rows) {...turnToJson(row.turn), 'context': row.context},
    ]),
  );
}
