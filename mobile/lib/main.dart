import 'package:firebase_core/firebase_core.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:maplibre_gl/maplibre_gl.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'providers/prefs_provider.dart';
import 'services/auth_service.dart';
import 'services/push_service.dart';
import 'ui/home_shell.dart';
import 'ui/theme.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();

  // The default virtual-display platform view renders a blank map under
  // Impeller on Vulkan-capable devices; hybrid composition draws correctly.
  MapLibreMap.useHybridComposition = true;

  // Load the owner's saved choices before the first frame so the UI opens
  // straight into their role, language, and home basin.
  final prefs = await SharedPreferences.getInstance();

  // Sign-in is Tayari's own (no third-party SDK to start). Restore the saved
  // session now, and confirm it with the server in the background — offline,
  // the person simply stays signed in.
  AuthService.restore(prefs);
  AuthService().refresh();

  // Firebase (android/app/google-services.json) carries risk-rise alerts.
  // Everything else works without it, so a failure here only hides the
  // notification switch.
  try {
    await Firebase.initializeApp();
    PushService.available = true;
  } catch (e) {
    debugPrint('Firebase did not start; notifications are off this session: $e');
  }

  runApp(
    ProviderScope(
      overrides: [sharedPrefsProvider.overrideWithValue(prefs)],
      child: const TayariApp(),
    ),
  );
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
