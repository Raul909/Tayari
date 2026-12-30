import 'dart:math' show max;

import 'package:flutter/foundation.dart';
import 'package:isar/isar.dart';

import '../models/basin.dart';
import '../models/forecast.dart';
import 'api/basin_api.dart';

/// Brings the basins and their forecasts from the API into the phone's
/// database, which is what the screens read. Offline, what is there stays.
class BasinSync {
  BasinSync(this._api, this._isar);

  static const _chartDays = 7;

  final BasinApi _api;
  final Isar _isar;

  /// Returns whether the server answered.
  Future<bool> syncBasins() async {
    try {
      final basins = await _api.basins();
      await _isar.writeTxn(() => _isar.basins.putAll(basins));
      return true;
    } catch (error) {
      debugPrint('Could not sync basins; using the saved ones. $error');
      return false;
    }
  }

  Future<void> syncForecast(
    String basinId, {
    required String role,
    required String language,
  }) async {
    try {
      final data = await _api.forecast(basinId, role: role, language: language);
      await _isar.writeTxn(() async {
        final forecast =
            await _isar.forecasts.where().basinIdEqualTo(basinId).findFirst() ??
            (Forecast()
              ..basinId = basinId
              ..advisoryKeys = []
              ..advisoryValues = []);
        _readForecast(data, forecast);
        final advisory = data['advisory'] as Map<String, dynamic>;
        forecast.keepAdvisory(
          _advisoryText(advisory),
          language: language,
          role: role,
          deliveredLanguage: advisory['language'] as String? ?? language,
        );
        await _isar.forecasts.put(forecast);
      });
    } catch (error) {
      debugPrint('Could not sync the forecast; using the saved one. $error');
    }
  }

  static void _readForecast(Map<String, dynamic> data, Forecast forecast) {
    final risk = data['risk'] as Map<String, dynamic>;
    final impact = data['impact'] as Map<String, dynamic>;
    final discharge = data['discharge'] as Map<String, dynamic>?;
    final days = discharge?['data'] as List? ?? const [];
    int count(String name) => (impact[name] as num? ?? 0).toInt();

    forecast
      ..riskLevel = risk['risk_level'] as String? ?? 'LOW'
      ..probability = (risk['probability'] as num).toDouble()
      ..thresholdExceedanceDays = risk['threshold_exceedance_days'] as int?
      ..peopleAtRisk = count('estimated_population_at_risk')
      ..schoolsAtRisk = count('schools_at_risk')
      ..clinicsAtRisk = count('clinics_at_risk') + count('hospitals_at_risk')
      ..dischargeSeries = [
        for (final day in days.skip(max(0, days.length - _chartDays)))
          ((day as Map)['discharge_mean'] as num? ?? 0).toDouble(),
      ]
      ..floodThreshold = (discharge?['flood_threshold'] as num? ?? 0).toDouble()
      ..lastSynced = DateTime.now();
  }

  /// The title, the body and the steps, as one text to read.
  static String _advisoryText(Map<String, dynamic> advisory) {
    final actions = advisory['actions'] as List? ?? const [];
    return [
      (advisory['title'] as String? ?? '').trim(),
      (advisory['body'] as String? ?? '').trim(),
      actions.map((action) => '• $action').join('\n'),
    ].where((part) => part.isNotEmpty).join('\n\n');
  }
}
