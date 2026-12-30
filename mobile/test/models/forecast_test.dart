import 'package:flutter_test/flutter_test.dart';
import 'package:tayari_mobile/models/forecast.dart';

void main() {
  test('advice is kept for each language and role, the newest replacing the last', () {
    final forecast = Forecast()
      ..advisoryKeys = []
      ..advisoryValues = [];

    forecast.keepAdvisory('Move', language: 'en', role: 'farmer', deliveredLanguage: 'en');
    forecast.keepAdvisory('Guur', language: 'so', role: 'farmer', deliveredLanguage: 'so');
    forecast.keepAdvisory('Move now', language: 'en', role: 'farmer', deliveredLanguage: 'en');

    expect(forecast.getAdvisory('en', 'farmer'), 'Move now');
    expect(forecast.getAdvisory('so', 'farmer'), 'Guur');
    expect(forecast.getAdvisory('so', 'general'), isNull);
  });

  test('advice that came in another language says which', () {
    // As saved by a version that did not keep the delivered language.
    final forecast = Forecast()
      ..advisoryKeys = ['sw_general']
      ..advisoryValues = ['Hama'];
    expect(forecast.getAdvisoryLanguage('sw', 'general'), isNull);

    forecast.keepAdvisory('Move', language: 'so', role: 'general', deliveredLanguage: 'en');
    expect(forecast.getAdvisoryLanguage('so', 'general'), 'en');
    expect(forecast.getAdvisoryLanguage('sw', 'general'), isNull);
  });
}
