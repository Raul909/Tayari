import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../models/basin.dart';
import '../../providers/basin_provider.dart';
import '../account/account_action.dart';
import '../shared/actions.dart';
import '../shared/spinner.dart';
import 'basin_detail_screen.dart';
import 'basin_list.dart';
import 'basin_map.dart';

/// The monitored river basins, on a map and in a list over it.
class BasinsScreen extends ConsumerStatefulWidget {
  const BasinsScreen({super.key});

  @override
  ConsumerState<BasinsScreen> createState() => _BasinsScreenState();
}

class _BasinsScreenState extends ConsumerState<BasinsScreen> {
  final _map = GlobalKey<BasinMapState>();
  bool _syncing = false;

  Future<void> _refresh() async {
    setState(() => _syncing = true);
    final sync = await ref.read(basinSyncProvider.future);
    final isUpToDate = await sync.syncBasins();
    if (!mounted) return;
    setState(() => _syncing = false);
    showMessage(
      context,
      isUpToDate ? 'Basins up to date.' : 'Could not reach the server. Showing cached data.',
    );
  }

  void _open(Basin basin) => openScreen(context, BasinDetailScreen(basin: basin));

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(
      title: const Text('Flood basins'),
      actions: [
        IconButton(
          icon: _syncing ? const Spinner() : const Icon(Icons.refresh),
          tooltip: 'Refresh',
          onPressed: _syncing ? null : _refresh,
        ),
        const AccountAction(),
      ],
    ),
    body: Stack(
      children: [
        BasinMap(key: _map, onOpen: _open),
        Positioned(
          left: 12,
          right: 12,
          bottom: 12,
          child: BasinList(
            onOpen: (basin) {
              _map.currentState?.moveTo(basin);
              _open(basin);
            },
          ),
        ),
      ],
    ),
  );
}
