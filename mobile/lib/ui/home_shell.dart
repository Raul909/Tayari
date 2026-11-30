import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../providers/places_provider.dart';
import '../providers/prefs_provider.dart';
import '../services/hazard_api.dart';
import '../services/push_service.dart';

import 'screens/community_reports_screen.dart';
import 'screens/dashboard_screen.dart';
import 'screens/my_area_screen.dart';
import 'screens/settings_screen.dart';

/// The four places the app goes, as a bottom navigation bar.
///
/// These used to be five unlabelled icons squeezed into the dashboard's app
/// bar — refresh, reports, feedback, settings, account — which on a small phone
/// meant guessing what each one did. Destinations now have names and sit under
/// the thumb; the app bar keeps only actions that belong to the current screen.
class HomeShell extends ConsumerStatefulWidget {
  const HomeShell({super.key});

  @override
  ConsumerState<HomeShell> createState() => _HomeShellState();
}

class _HomeShellState extends ConsumerState<HomeShell> {
  int _index = 0;

  @override
  void initState() {
    super.initState();
    // Risk-rise alerts: a tap opens the place on My area; one that arrives
    // while the app is open is shown here, since Android will not.
    WidgetsBinding.instance.addPostFrameCallback((_) {
      PushService.listen(
        prefs: ref.read(sharedPrefsProvider),
        places: () => [for (final p in ref.read(savedPlacesProvider)) p.place],
        openPlace: _openPlace,
        onForeground: (title, body, place) {
          if (!mounted) return;
          ScaffoldMessenger.of(context).showSnackBar(SnackBar(
            content: Text(body.isEmpty ? title : '$title\n$body'),
            duration: const Duration(seconds: 8),
            action: place == null ? null : SnackBarAction(label: 'Open', onPressed: () => _openPlace(place)),
          ));
        },
      );
    });
  }

  void _openPlace(Place place) {
    if (!mounted) return;
    setState(() => _index = 0);
    ref.read(openPlaceRequestProvider.notifier).state = place;
  }

  // Built once and kept alive in an IndexedStack, so switching tabs does not
  // reload the map or lose a half-typed search.
  static const _screens = <Widget>[
    MyAreaScreen(),
    DashboardScreen(),
    CommunityReportsScreen(),
    SettingsScreen(),
  ];

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: IndexedStack(index: _index, children: _screens),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _index,
        onDestinationSelected: (i) => setState(() => _index = i),
        destinations: const [
          NavigationDestination(
            icon: Icon(Icons.place_outlined),
            selectedIcon: Icon(Icons.place),
            label: 'My area',
          ),
          NavigationDestination(
            icon: Icon(Icons.water_outlined),
            selectedIcon: Icon(Icons.water),
            label: 'Basins',
          ),
          NavigationDestination(
            icon: Icon(Icons.forum_outlined),
            selectedIcon: Icon(Icons.forum),
            label: 'Reports',
          ),
          NavigationDestination(
            icon: Icon(Icons.settings_outlined),
            selectedIcon: Icon(Icons.settings),
            label: 'Settings',
          ),
        ],
      ),
    );
  }
}
