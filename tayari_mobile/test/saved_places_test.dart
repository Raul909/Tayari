import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:tayari_mobile/providers/places_provider.dart';
import 'package:tayari_mobile/services/hazard_api.dart';

void main() {
  const nairobi = Place(latitude: -1.28641, longitude: 36.81723, name: 'Nairobi', country: 'Kenya', countryCode: 'ke');
  const bor = Place(latitude: 6.21, longitude: 31.56, name: 'Bor', country: 'South Sudan', countryCode: 'ss');

  setUp(() => SharedPreferences.setMockInitialValues({}));

  test('a guest saves, deduplicates and removes places on the phone', () async {
    final prefs = await SharedPreferences.getInstance();
    final places = SavedPlacesNotifier(prefs);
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
    final first = SavedPlacesNotifier(prefs);
    await first.onUser(null);
    await first.save(bor);

    final second = SavedPlacesNotifier(prefs);
    await second.onUser(null);
    expect(second.state.single.place.name, 'Bor');
    expect(second.state.single.place.countryCode, 'ss');
  });
}
