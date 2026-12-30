import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:isar/isar.dart';
import 'package:path_provider/path_provider.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../models/basin.dart';
import '../models/forecast.dart';
import '../models/report.dart';

/// Small things kept on the phone: the person's choices, session and places.
/// Loaded and overridden in main(), so the app can read them synchronously.
final sharedPrefsProvider = Provider<SharedPreferences>(
  (ref) => throw UnimplementedError('sharedPrefsProvider must be overridden in main()'),
);

/// The database on the phone: basins, forecasts and queued reports.
final isarProvider = FutureProvider<Isar>((ref) async {
  final folder = await getApplicationDocumentsDirectory();
  return Isar.open([BasinSchema, ForecastSchema, CommunityReportSchema], directory: folder.path);
});
