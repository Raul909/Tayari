import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../models/place.dart';
import '../providers/places_provider.dart';
import '../providers/push_provider.dart';
import 'basins/basins_screen.dart';
import 'my_area/my_area_screen.dart';
import 'reports/community_reports_screen.dart';
import 'settings/settings_screen.dart';

/// The four places the app goes, as a bottom navigation bar. Destinations have
/// names and sit under the thumb; the app bar keeps only actions that belong to
/// the current screen.
class HomeShell extends ConsumerStatefulWidget {
  const HomeShell({super.key});

  @override
  ConsumerState<HomeShell> createState() => _HomeShellState();
}

class _HomeShellState extends ConsumerState<HomeShell> {
  // Kept alive in an IndexedStack, so switching tabs does not reload the map or
  // lose a half-typed search.
  static const _screens = <Widget>[
    MyAreaScreen(),
    BasinsScreen(),
    CommunityReportsScreen(),
    SettingsScreen(),
  ];

  int _index = 0;

  @override
  void initState() {
    super.initState();
    final push = ref.read(pushServiceProvider);
    // The server's list of places to watch follows the phone's.
    ref.listenManual(
      savedPlacesProvider,
      (_, places) => push.sync(places.map((saved) => saved.place)),
      fireImmediately: true,
    );
    WidgetsBinding.instance.addPostFrameCallback((_) {
      push.listen(
        places: () => ref.read(savedPlacesProvider).map((saved) => saved.place),
        openPlace: _openPlace,
        onForeground: _showAlert,
      );
    });
  }

  void _openPlace(Place place) {
    if (!mounted) return;
    setState(() => _index = 0);
    ref.read(openPlaceRequestProvider.notifier).state = place;
  }

  /// An alert that arrives while the app is open, since Android will not show it.
  void _showAlert(String title, String body, Place? place) {
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(body.isEmpty ? title : '$title\n$body'),
        duration: const Duration(seconds: 8),
        action: place == null
            ? null
            : SnackBarAction(label: 'Open', onPressed: () => _openPlace(place)),
      ),
    );
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    body: IndexedStack(index: _index, children: _screens),
    bottomNavigationBar: NavigationBar(
      selectedIndex: _index,
      onDestinationSelected: (index) => setState(() => _index = index),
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
