import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:tayari_mobile/models/hazard_profile.dart';
import 'package:tayari_mobile/models/place.dart';
import 'package:tayari_mobile/models/risk_level.dart';
import 'package:tayari_mobile/services/hazard_cache.dart';

void main() {
  group('Place.label', () {
    test('drops the duplicated admin area geocoders produce', () {
      const p = Place(
        latitude: 27.7,
        longitude: 85.3,
        name: 'Kathmandu',
        admin1: 'Kathmandu',
        country: 'Nepal',
      );
      expect(p.label, 'Kathmandu, Nepal');
    });

    test('falls back to coordinates when unnamed', () {
      const p = Place(latitude: -1.2864, longitude: 36.8172);
      expect(p.label, '-1.286, 36.817');
    });

    test('takes the server name without overwriting a chosen one', () {
      const unnamed = Place(latitude: 1, longitude: 2);
      expect(unnamed.withServerLocation({'name': 'Server'}).name, 'Server');
      const named = Place(latitude: 1, longitude: 2, name: 'Mine');
      expect(named.withServerLocation({'name': 'Server'}).name, 'Mine');
    });

    test('query omits null fields', () {
      const p = Place(latitude: 1, longitude: 2, name: 'X');
      expect(p.query, {'lat': 1.0, 'lon': 2.0, 'name': 'X'});
    });
  });

  test('Place.key is the id the server gives a place', () {
    // place_id() in backend/app/services/place_status.py: no trailing zeros.
    expect(const Place(latitude: 6.21, longitude: 31.56).key, '6.21,31.56');
    expect(const Place(latitude: 4.74004, longitude: 45).key, '4.74,45.0');
    expect(const Place(latitude: -1.28641, longitude: 36.81723).key, '-1.2864,36.8172');
  });

  test('HazardCache keeps the last place and profile, with its age', () async {
    SharedPreferences.setMockInitialValues({});
    final cache = HazardCache(await SharedPreferences.getInstance());
    expect(cache.place, isNull);
    expect(cache.profile, isNull);

    await cache.savePlace(const Place(latitude: 4.74, longitude: 45.2, name: 'Beledweyne'));
    await cache.saveProfile(
      HazardProfile.fromJson({
        'overall_risk': 'HIGH',
        'hazards': <Object>[],
        'generated_at': '2026-12-01T06:00:00Z',
      }),
    );

    expect(cache.place!.name, 'Beledweyne');
    expect(cache.profile!.overallRisk, RiskLevel.high);
    expect(cache.profile!.assessedAt!.toUtc(), DateTime.utc(2026, 12, 1, 6));
  });
}
