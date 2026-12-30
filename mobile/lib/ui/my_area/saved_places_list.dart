import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../models/place.dart';
import '../../models/risk_level.dart';
import '../../providers/places_provider.dart';
import '../shared/bordered_card.dart';
import '../theme.dart';
import 'notification_switch.dart';

/// The places someone follows, each with its current level and a mark on any
/// place whose level has risen since they last opened it — the same list the
/// website shows.
class SavedPlacesList extends ConsumerWidget {
  const SavedPlacesList({super.key, required this.current, required this.onSelect});

  final Place? current;
  final ValueChanged<Place> onSelect;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final places = ref.watch(savedPlacesProvider);
    if (places.isEmpty) return const SizedBox.shrink();
    final levels = ref.watch(placeLevelsProvider).valueOrNull ?? const {};
    final seen = ref.watch(seenLevelsProvider);

    return Padding(
      padding: const EdgeInsets.only(top: 12),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Row(
            children: [
              Expanded(
                child: Text(
                  'Your places',
                  style: TextStyle(
                    fontSize: 12.5,
                    fontWeight: FontWeight.w600,
                    color: AppColors.textMuted,
                  ),
                ),
              ),
              NotificationSwitch(),
            ],
          ),
          const SizedBox(height: 2),
          BorderedCard(
            padding: EdgeInsets.zero,
            radius: 4,
            child: Column(
              children: [
                for (final (index, saved) in places.indexed) ...[
                  if (index > 0) const Divider(height: 1, color: AppColors.border),
                  _PlaceRow(
                    place: saved.place,
                    level: levels[saved.place.key],
                    levelSeen: seen[saved.place.key],
                    isCurrent: current?.isSameSpot(saved.place) ?? false,
                    onTap: () => _select(ref, saved.place, levels[saved.place.key]),
                  ),
                ],
              ],
            ),
          ),
        ],
      ),
    );
  }

  void _select(WidgetRef ref, Place place, RiskLevel? level) {
    if (level != null) ref.read(seenLevelsProvider.notifier).see(place, level);
    onSelect(place);
  }
}

class _PlaceRow extends StatelessWidget {
  const _PlaceRow({
    required this.place,
    required this.level,
    required this.levelSeen,
    required this.isCurrent,
    required this.onTap,
  });

  final Place place;

  /// The level now, once known.
  final RiskLevel? level;

  /// The level when they last opened the place.
  final RiskLevel? levelSeen;
  final bool isCurrent;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final level = this.level;
    final levelSeen = this.levelSeen;
    return InkWell(
      onTap: onTap,
      child: Container(
        color: isCurrent ? AppColors.accent.withValues(alpha: 0.08) : null,
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 11),
        child: Row(
          children: [
            Expanded(
              child: Text(
                place.name ?? place.label,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  fontSize: 15,
                  fontWeight: isCurrent ? FontWeight.w600 : FontWeight.w400,
                ),
              ),
            ),
            if (level != null) ...[
              Container(width: 10, height: 10, color: AppColors.risk(level)),
              const SizedBox(width: 6),
              Text(
                level.label,
                style: TextStyle(
                  fontSize: 13,
                  fontWeight: FontWeight.w600,
                  color: AppColors.riskText(level),
                ),
              ),
              if (levelSeen != null && level > levelSeen) const _RisenTag(),
            ],
          ],
        ),
      ),
    );
  }
}

class _RisenTag extends StatelessWidget {
  const _RisenTag();

  @override
  Widget build(BuildContext context) => Container(
    margin: const EdgeInsets.only(left: 8),
    padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
    decoration: BoxDecoration(color: AppColors.riskHigh, borderRadius: BorderRadius.circular(4)),
    child: const Text(
      'risen',
      style: TextStyle(fontSize: 11, fontWeight: FontWeight.w700, color: Colors.white),
    ),
  );
}
