import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../services/api/account_api.dart';
import '../services/api/assistant_api.dart';
import '../services/api/basin_api.dart';
import '../services/api/feedback_api.dart';
import '../services/api/hazard_api.dart';
import '../services/api/report_api.dart';
import 'auth_provider.dart';

// The same for everyone.
final hazardApiProvider = Provider<HazardApi>((ref) => HazardApi());
final basinApiProvider = Provider<BasinApi>((ref) => BasinApi());
final reportApiProvider = Provider<ReportApi>((ref) => ReportApi());

// Made as the signed-in person when there is one.
final accountApiProvider = Provider<AccountApi>(
  (ref) => AccountApi(ref.watch(sessionTokenProvider)),
);
final assistantApiProvider = Provider<AssistantApi>(
  (ref) => AssistantApi(ref.watch(sessionTokenProvider)),
);
final feedbackApiProvider = Provider<FeedbackApi>(
  (ref) => FeedbackApi(ref.watch(sessionTokenProvider)),
);
