import 'dart:io' show Platform;

import 'package:flutter/foundation.dart' show kIsWeb, kReleaseMode;

/// The deployed API, served through Tayari's edge gateway on Cloudflare.
///
/// The gateway answers from cache for places people have recently checked,
/// and keeps answering with the last saved copy if the server is down.
const kEdgeBase = 'https://tayari.pages.dev';

/// The API's own address (Tayari's Coolify server), used only when the
/// gateway itself fails.
const kDirectBase = 'https://tayari-api.187.127.117.167.sslip.io';

/// The server this build talks to, without the `/api` every endpoint is under.
///
///   1. An explicit `--dart-define=API_BASE_URL=...` always wins.
///   2. Release builds, the ones people install, use the deployed server.
///   3. Debug and profile builds use the local dev server, which the Android
///      emulator reaches at 10.0.2.2 and everything else at 127.0.0.1.
final String serverAddress = () {
  const override = String.fromEnvironment('API_BASE_URL');
  if (override.isNotEmpty) return override.replaceFirst(RegExp(r'/api/?$'), '');
  if (kReleaseMode) return kEdgeBase;
  if (!kIsWeb && Platform.isAndroid) return 'http://10.0.2.2:8000';
  return 'http://127.0.0.1:8000';
}();
