import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:isar/isar.dart';

import '../models/basin.dart';
import '../models/forecast.dart';
import '../services/basin_sync.dart';
import '../services/report_queue.dart';
import 'api_providers.dart';
import 'storage_providers.dart';

final basinSyncProvider = FutureProvider<BasinSync>(
  (ref) async => BasinSync(ref.watch(basinApiProvider), await ref.watch(isarProvider.future)),
);

final reportQueueProvider = FutureProvider<ReportQueue>(
  (ref) async => ReportQueue(ref.watch(reportApiProvider), await ref.watch(isarProvider.future)),
);

/// The basins saved on the phone, at once, and again whenever they change.
/// Starts a sync in the background the first time anything asks for them.
final basinsStreamProvider = StreamProvider<List<Basin>>((ref) async* {
  final isar = await ref.watch(isarProvider.future);
  ref.read(basinSyncProvider.future).then((sync) => sync.syncBasins()).ignore();
  yield* isar.basins.where().watch(fireImmediately: true);
});

/// The forecast saved on the phone for one basin; null until there is one.
final forecastStreamProvider = StreamProvider.family<Forecast?, String>((ref, basinId) async* {
  final isar = await ref.watch(isarProvider.future);
  yield* isar.forecasts
      .where()
      .basinIdEqualTo(basinId)
      .watch(fireImmediately: true)
      .map((forecasts) => forecasts.firstOrNull);
});
