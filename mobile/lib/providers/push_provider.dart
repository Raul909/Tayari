import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../services/push_service.dart';
import 'auth_provider.dart';
import 'storage_providers.dart';

/// Whether Firebase, which carries the alerts, started. Overridden in main().
final pushAvailableProvider = Provider<bool>((ref) => false);

final pushServiceProvider = Provider<PushService>(
  (ref) => PushService(
    ref.watch(sharedPrefsProvider),
    isAvailable: ref.watch(pushAvailableProvider),
    token: ref.watch(sessionTokenProvider),
  ),
);
