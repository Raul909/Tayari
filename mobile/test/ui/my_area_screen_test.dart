import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:tayari_mobile/models/advice.dart';
import 'package:tayari_mobile/models/hazard_profile.dart';
import 'package:tayari_mobile/models/place.dart';
import 'package:tayari_mobile/models/risk_level.dart';
import 'package:tayari_mobile/providers/api_providers.dart';
import 'package:tayari_mobile/providers/storage_providers.dart';
import 'package:tayari_mobile/services/api/hazard_api.dart';
import 'package:tayari_mobile/ui/hazard/hazard_detail_screen.dart';
import 'package:tayari_mobile/ui/my_area/my_area_screen.dart';

const _profile = {
  'overall_risk': 'HIGH',
  'headline': 'Volcanic activity leads at Manila',
  'partial': false,
  'languages': ['en'],
  'screened_out': ['tsunami'],
  'location': {'name': 'Manila', 'country': 'Philippines'},
  'hazards': [
    {
      'hazard': 'volcano',
      'risk_level': 'HIGH',
      'headline': 'Taal is erupting — 66 km away',
      'onset': 'hours',
      'susceptibility': 0.9,
      'indicators': [
        {'label': 'Distance', 'value': '66 km'},
      ],
      'events': [],
      'data_sources': ['Smithsonian GVP'],
    },
    {
      'hazard': 'flood',
      'risk_level': 'LOW',
      'headline': 'River levels are normal',
      'onset': 'days',
      'susceptibility': 0.2,
      'indicators': [],
      'events': [],
      'data_sources': [],
    },
  ],
};

const _advice = {
  'advisory': {
    'title': 'Volcano — High at Manila',
    'body': 'Keep dust masks ready.',
    'actions': ['Stay out of river valleys'],
    'language': 'en',
    'requested_language': 'en',
    'ai_generated': false,
  },
};

class _FakeApi extends HazardApi {
  @override
  Future<HazardProfile> profile(Place place) async => HazardProfile.fromJson(_profile);

  @override
  Future<Advice> advice(
    String hazard,
    Place place, {
    required String role,
    required String language,
  }) async => Advice.fromJson(_advice);

  @override
  Future<List<Place>> search(String query) async => [];

  @override
  Future<Map<String, RiskLevel>> levels(Iterable<Place> places) async => {
    for (final place in places) place.key: RiskLevel.high,
  };
}

Future<void> _pump(WidgetTester tester, Map<String, Object> stored) async {
  SharedPreferences.setMockInitialValues(stored);
  final prefs = await SharedPreferences.getInstance();
  await tester.pumpWidget(
    ProviderScope(
      overrides: [
        sharedPrefsProvider.overrideWithValue(prefs),
        hazardApiProvider.overrideWithValue(_FakeApi()),
      ],
      child: const MaterialApp(home: MyAreaScreen()),
    ),
  );
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('first launch offers location, search and examples', (tester) async {
    await _pump(tester, {});
    expect(find.text('What could affect where you are?'), findsOneWidget);
    expect(find.text('Use my location'), findsOneWidget);
    expect(find.text('Nairobi'), findsOneWidget);
  });

  testWidgets('picking a place shows the answer and opens a hazard', (tester) async {
    await _pump(tester, {});
    await tester.tap(find.text('Manila'));
    await tester.pumpAndSettle();

    expect(find.text('Take action'), findsOneWidget);
    expect(find.text('Taal is erupting — 66 km away'), findsOneWidget);
    final list = find
        .descendant(of: find.byType(ListView), matching: find.byType(Scrollable))
        .first;
    await tester.scrollUntilVisible(
      find.textContaining('Not relevant here: Tsunami'),
      200,
      scrollable: list,
    );
    expect(find.textContaining('Not relevant here: Tsunami'), findsOneWidget);

    await tester.scrollUntilVisible(find.text('What to do about volcano'), -200, scrollable: list);
    await tester.tap(find.text('What to do about volcano'));
    await tester.pumpAndSettle();
    expect(find.byType(HazardDetailScreen), findsOneWidget);
    expect(find.text('Stay out of river valleys'), findsOneWidget);
  });

  testWidgets('a saved place shows its level, and that it has risen', (tester) async {
    await _pump(tester, {
      'tayari.places': '[{"latitude":6.21,"longitude":31.56,"name":"Bor"}]',
      'tayari.places.seen': '{"6.21,31.56":"LOW"}',
    });
    expect(find.text('Bor'), findsOneWidget);
    expect(find.text('High'), findsOneWidget);
    expect(find.text('risen'), findsOneWidget);

    // Opening it is seeing the new level.
    await tester.tap(find.text('Bor'));
    await tester.pumpAndSettle();
    expect(find.text('risen'), findsNothing);
  });
}
