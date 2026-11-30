import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../providers/places_provider.dart';
import '../../providers/prefs_provider.dart';
import '../../services/account_api.dart';
import '../../services/hazard_api.dart';
import '../../services/push_service.dart';
import '../theme.dart';

const _rank = {'LOW': 0, 'MODERATE': 1, 'HIGH': 2, 'EXTREME': 3};
const _word = {'LOW': 'Low', 'MODERATE': 'Moderate', 'HIGH': 'High', 'EXTREME': 'Extreme'};
const _kSeen = 'tayari.places.seen';

String _id(Place p) => '${p.latitude.toStringAsFixed(4)},${p.longitude.toStringAsFixed(4)}';

/// Remember the level someone saw when they opened a place, so a later rise
/// can be marked. Called by My area whenever a profile loads.
Future<void> markPlaceSeen(SharedPreferences prefs, Place place, String? level) async {
  if (level == null) return;
  final seen = _readSeen(prefs);
  seen[_id(place)] = level;
  await prefs.setString(_kSeen, jsonEncode(seen));
}

Map<String, String> _readSeen(SharedPreferences prefs) {
  try {
    return Map<String, String>.from(jsonDecode(prefs.getString(_kSeen) ?? '{}') as Map);
  } catch (_) {
    return {};
  }
}

/// The places someone follows, each with its current level and a mark on any
/// place whose level has risen since they last opened it — the same list the
/// website shows.
class SavedPlacesList extends ConsumerStatefulWidget {
  const SavedPlacesList({super.key, required this.current, required this.onSelect});

  final Place? current;
  final ValueChanged<Place> onSelect;

  @override
  ConsumerState<SavedPlacesList> createState() => _SavedPlacesListState();
}

class _SavedPlacesListState extends ConsumerState<SavedPlacesList> {
  Map<String, Map<String, dynamic>> _status = {};
  String _loadedFor = '';
  bool _busy = false;

  Future<void> _toggleNotify(List<SavedPlace> places) async {
    final prefs = ref.read(sharedPrefsProvider);
    final messenger = ScaffoldMessenger.of(context);
    setState(() => _busy = true);
    String message;
    if (PushService.wanted(prefs)) {
      await PushService.disable(prefs);
      message = 'Notifications off. You will no longer be alerted about your places.';
    } else {
      final problem = await PushService.enable(prefs, [for (final p in places) p.place]);
      message = problem ?? 'Notifications on. You will be alerted when the risk rises at your places.';
    }
    if (!mounted) return;
    setState(() => _busy = false);
    messenger.showSnackBar(SnackBar(content: Text(message)));
  }

  Future<void> _loadStatus(List<SavedPlace> places) async {
    final key = places.map((p) => p.key).join('|');
    if (key == _loadedFor || places.isEmpty) return;
    _loadedFor = key;
    // The server's list for alerts follows the phone's.
    PushService.sync(ref.read(sharedPrefsProvider), [for (final p in places) p.place]);
    try {
      final rows = await AccountApi().statuses([for (final p in places) p.place]);
      if (!mounted) return;
      final prefs = ref.read(sharedPrefsProvider);
      final seen = _readSeen(prefs);
      var changed = false;
      for (final r in rows) {
        final id = r['id'] as String?;
        final level = r['level'] as String?;
        if (id != null && level != null && !seen.containsKey(id)) {
          seen[id] = level; // first sighting sets the baseline
          changed = true;
        }
      }
      if (changed) await prefs.setString(_kSeen, jsonEncode(seen));
      setState(() => _status = {for (final r in rows) r['id'] as String: r});
    } catch (_) {
      _loadedFor = ''; // offline: try again next time
    }
  }

  @override
  Widget build(BuildContext context) {
    final places = ref.watch(savedPlacesProvider);
    if (places.isEmpty) return const SizedBox.shrink();
    WidgetsBinding.instance.addPostFrameCallback((_) => _loadStatus(places));
    final seen = _readSeen(ref.read(sharedPrefsProvider));

    return Padding(
      padding: const EdgeInsets.only(top: 12),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Expanded(
                child: Text('Your places',
                    style: TextStyle(fontSize: 12.5, fontWeight: FontWeight.w600, color: AppColors.textMuted)),
              ),
              if (PushService.available)
                TextButton.icon(
                  onPressed: _busy ? null : () => _toggleNotify(places),
                  icon: Icon(
                    PushService.wanted(ref.read(sharedPrefsProvider))
                        ? Icons.notifications_active
                        : Icons.notifications_none,
                    size: 18,
                  ),
                  label: Text(PushService.wanted(ref.read(sharedPrefsProvider))
                      ? 'Notifications on'
                      : 'Notify me when risk rises'),
                ),
            ],
          ),
          const SizedBox(height: 2),
          DecoratedBox(
            decoration: BoxDecoration(
              color: AppColors.surface,
              border: Border.all(color: AppColors.border),
              borderRadius: BorderRadius.circular(4),
            ),
            child: Column(
              children: [
                for (var i = 0; i < places.length; i++) ...[
                  if (i > 0) const Divider(height: 1, color: AppColors.border),
                  _row(places[i], seen),
                ],
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _row(SavedPlace saved, Map<String, String> seen) {
    final status = _status[_id(saved.place)];
    final level = status?['level'] as String?;
    final before = seen[_id(saved.place)];
    final rose = level != null && before != null && (_rank[level] ?? 0) > (_rank[before] ?? 0);
    final current = widget.current != null && _id(widget.current!) == _id(saved.place);

    return InkWell(
      onTap: () async {
        await markPlaceSeen(ref.read(sharedPrefsProvider), saved.place, level);
        widget.onSelect(saved.place);
        if (mounted) setState(() {});
      },
      child: Container(
        color: current ? AppColors.accent.withValues(alpha: 0.08) : null,
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 11),
        child: Row(
          children: [
            Expanded(
              child: Text(
                saved.place.name ?? saved.place.label,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(fontSize: 15, fontWeight: current ? FontWeight.w600 : FontWeight.w400),
              ),
            ),
            if (level != null) ...[
              Container(width: 10, height: 10, color: AppColors.risk(level)),
              const SizedBox(width: 6),
              Text(_word[level] ?? level,
                  style: TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: AppColors.riskText(level))),
            ],
            if (rose) ...[
              const SizedBox(width: 8),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                decoration: BoxDecoration(color: AppColors.riskHigh, borderRadius: BorderRadius.circular(4)),
                child: const Text('risen',
                    style: TextStyle(fontSize: 11, fontWeight: FontWeight.w700, color: Colors.white)),
              ),
            ],
          ],
        ),
      ),
    );
  }
}
