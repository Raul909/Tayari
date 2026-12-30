import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:tayari_mobile/models/place.dart';
import 'package:tayari_mobile/models/risk_level.dart';
import 'package:tayari_mobile/models/saved_place.dart';
import 'package:tayari_mobile/models/tayari_user.dart';
import 'package:tayari_mobile/providers/places_provider.dart';
import 'package:tayari_mobile/services/api/account_api.dart';

/// An account that keeps its places in memory, numbered as they are added.
class _FakeAccount extends AccountApi {
  _FakeAccount([this.saved = const []]) : super(() => 'token');

  List<SavedPlace> saved;

  @override
  Future<List<SavedPlace>> places() async => saved;

  @override
  Future<SavedPlace> savePlace(Place place) async {
    final added = SavedPlace(place, id: saved.length + 1);
    saved = [...saved, added];
    return added;
  }

  @override
  Future<void> removePlace(int id) async => saved = [...saved.where((place) => place.id != id)];
}

void main() {
  const nairobi = Place(
    latitude: -1.28641,
    longitude: 36.81723,
    name: 'Nairobi',
    country: 'Kenya',
    countryCode: 'ke',
  );
  const bor = Place(
    latitude: 6.21,
    longitude: 31.56,
    name: 'Bor',
    country: 'South Sudan',
    countryCode: 'ss',
  );

  setUp(() => SharedPreferences.setMockInitialValues({}));

  test('a guest saves, deduplicates and removes places on the phone', () async {
    final prefs = await SharedPreferences.getInstance();
    final places = SavedPlacesNotifier(prefs, _FakeAccount());
    await places.onUser(null);

    await places.save(nairobi);
    await places.save(nairobi); // same spot again: no duplicate
    await places.save(bor);
    expect(places.state.map((p) => p.place.name), ['Nairobi', 'Bor']);
    expect(places.isSaved(const Place(latitude: -1.28641, longitude: 36.81723)), isTrue);

    await places.remove(nairobi);
    expect(places.state.map((p) => p.place.name), ['Bor']);
  });

  test("a guest's places survive a restart", () async {
    final prefs = await SharedPreferences.getInstance();
    final first = SavedPlacesNotifier(prefs, _FakeAccount());
    await first.onUser(null);
    await first.save(bor);

    final second = SavedPlacesNotifier(prefs, _FakeAccount());
    await second.onUser(null);
    expect(second.state.single.place.name, 'Bor');
    expect(second.state.single.place.countryCode, 'ss');
  });

  test('places saved as a guest move into the account at sign-in, and leave at sign-out', () async {
    final prefs = await SharedPreferences.getInstance();
    final account = _FakeAccount();
    final places = SavedPlacesNotifier(prefs, account);
    await places.onUser(null);
    await places.save(nairobi);

    await places.onUser(const TayariUser(id: 'ayen'));
    expect(account.saved.single.place.name, 'Nairobi');
    await places.save(bor);
    await places.remove(nairobi);
    expect(account.saved.single.place.name, 'Bor');
    expect(places.state.single.place.name, 'Bor');

    await places.onUser(null);
    expect(places.state, isEmpty);
    expect(prefs.getString('tayari.places.account'), isNull);
  });

  test('a rise is measured from the level last seen', () async {
    final prefs = await SharedPreferences.getInstance();
    final seen = SeenLevelsNotifier(prefs);
    await seen.addFirstSightings({bor.key: RiskLevel.low});
    await seen.addFirstSightings({bor.key: RiskLevel.high}); // not seen yet
    expect(seen.state[bor.key], RiskLevel.low);

    await seen.see(bor, RiskLevel.high);
    expect(SeenLevelsNotifier(prefs).state[bor.key], RiskLevel.high);
  });
}
