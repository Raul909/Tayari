import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../services/assistant_history.dart';
import 'api_providers.dart';
import 'storage_providers.dart';

final assistantHistoryProvider = Provider<AssistantHistory>(
  (ref) => AssistantHistory(ref.watch(sharedPrefsProvider), ref.watch(assistantApiProvider)),
);
