import 'package:firebase_core/firebase_core.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:maplibre_gl/maplibre_gl.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'providers/push_provider.dart';
import 'providers/storage_providers.dart';
import 'ui/home_shell.dart';
import 'ui/theme.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();

  // The default virtual-display platform view renders a blank map under
  // Impeller on Vulkan-capable devices; hybrid composition draws correctly.
  MapLibreMap.useHybridComposition = true;

  // Loaded before the first frame, so the app opens straight into the owner's
  // role, language, places and session.
  final prefs = await SharedPreferences.getInstance();
  final pushAvailable = await _startFirebase();

  runApp(
    ProviderScope(
      overrides: [
        sharedPrefsProvider.overrideWithValue(prefs),
        pushAvailableProvider.overrideWithValue(pushAvailable),
      ],
      child: const TayariApp(),
    ),
  );
}

/// Firebase (android/app/google-services.json) carries risk-rise alerts.
/// Everything else works without it, so a failure here only hides the
/// notification switch.
Future<bool> _startFirebase() async {
  try {
    await Firebase.initializeApp();
    return true;
  } catch (error) {
    debugPrint('Firebase did not start; notifications are off this session: $error');
    return false;
  }
}

class TayariApp extends StatelessWidget {
  const TayariApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Tayari',
      debugShowCheckedModeBanner: false,
      theme: buildTayariTheme(),
      home: const HomeShell(),
    );
  }
}
