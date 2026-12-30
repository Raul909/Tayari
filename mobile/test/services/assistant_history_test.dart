import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:tayari_mobile/models/chat_turn.dart';
import 'package:tayari_mobile/models/place.dart';
import 'package:tayari_mobile/services/api/assistant_api.dart';
import 'package:tayari_mobile/services/assistant_history.dart';

const _bor = Place(latitude: 6.21, longitude: 31.56, name: 'Bor');
const _nairobi = Place(latitude: -1.2864, longitude: 36.8172, name: 'Nairobi');

class _FakeAssistant extends AssistantApi {
  _FakeAssistant() : super(() => 'token');

  final imported = <String>[];

  @override
  Future<void> importMemory(List<ChatTurn> turns, Place place) async =>
      imported.addAll(turns.map((turn) => turn.content));

  @override
  Future<List<RememberedTurn>> memory() async => [
    (context: 'loc:6.21,31.56', turn: const ChatTurn.fromTayari('From the account')),
    (context: 'loc:0.00,0.00', turn: const ChatTurn.fromTayari('About elsewhere')),
  ];
}

void main() {
  late SharedPreferences prefs;
  late _FakeAssistant api;
  late AssistantHistory history;

  setUp(() async {
    SharedPreferences.setMockInitialValues({});
    prefs = await SharedPreferences.getInstance();
    api = _FakeAssistant();
    history = AssistantHistory(prefs, api);
  });

  List<String> onPhone(Place place) => [for (final turn in history.onPhone(place)) turn.content];

  test('a guest\'s conversations stay on the phone, one for each place', () async {
    await history.keepOnPhone(_bor, const [ChatTurn.fromUser('Is the road open?')]);
    await history.keepOnPhone(_nairobi, const [ChatTurn.fromUser('Will it rain?')]);
    expect(onPhone(_bor), ['Is the road open?']);

    await history.forgetOnPhone(_bor);
    expect(onPhone(_bor), isEmpty);
    expect(onPhone(_nairobi), ['Will it rain?']);
  });

  test('only the latest twenty turns are kept', () async {
    await history.keepOnPhone(_bor, [for (var i = 0; i < 25; i++) ChatTurn.fromUser('$i')]);
    expect(onPhone(_bor), [for (var i = 5; i < 25; i++) '$i']);
  });

  test('they move into the account at sign-in', () async {
    await history.keepOnPhone(_bor, const [ChatTurn.fromUser('I keep goats')]);
    final remembered = await history.inAccount(_bor);
    expect(api.imported, ['I keep goats']);
    expect(onPhone(_bor), isEmpty);
    expect(remembered.map((turn) => turn.content), ['From the account']);
  });
}
