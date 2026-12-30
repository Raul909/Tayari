import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../models/basin.dart';
import '../../providers/basin_provider.dart';
import '../../providers/prefs_provider.dart';
import '../theme.dart';

/// The basins with their risk, the person's home basin first, on a panel that
/// floats over the map.
class BasinList extends ConsumerWidget {
  const BasinList({super.key, required this.onOpen});

  final ValueChanged<Basin> onOpen;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final homeBasinId = ref.watch(userPrefsProvider).homeBasinId;
    return Container(
      constraints: const BoxConstraints(maxHeight: 260),
      decoration: BoxDecoration(
        color: AppColors.surface,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: AppColors.border),
        boxShadow: const [
          BoxShadow(color: Color(0x14000000), blurRadius: 12, offset: Offset(0, 4)),
        ],
      ),
      child: Material(
        type: MaterialType.transparency,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Padding(
              padding: EdgeInsets.fromLTRB(16, 14, 16, 8),
              child: Text(
                'Monitored basins',
                style: TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w600,
                  letterSpacing: 0.4,
                  color: AppColors.textMuted,
                ),
              ),
            ),
            Flexible(
              child: ref
                  .watch(basinsStreamProvider)
                  .when(
                    data: (basins) => basins.isEmpty
                        ? const Padding(
                            padding: EdgeInsets.all(24),
                            child: Center(
                              child: Text(
                                'No data yet — syncing…',
                                style: TextStyle(color: AppColors.textMuted),
                              ),
                            ),
                          )
                        : _list(basins, homeBasinId),
                    loading: () => const Padding(
                      padding: EdgeInsets.all(24),
                      child: Center(child: CircularProgressIndicator()),
                    ),
                    error: (_, _) => const Padding(
                      padding: EdgeInsets.all(20),
                      child: Text(
                        'Could not load basins. Pull to refresh when back online.',
                        style: TextStyle(color: AppColors.riskHigh),
                      ),
                    ),
                  ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _list(List<Basin> basins, String? homeBasinId) {
    bool isHome(Basin basin) => basin.basinId == homeBasinId;
    final homeFirst = [...basins.where(isHome), ...basins.where((basin) => !isHome(basin))];
    return ListView.separated(
      shrinkWrap: true,
      padding: const EdgeInsets.only(bottom: 8),
      itemCount: homeFirst.length,
      separatorBuilder: (_, _) => const Divider(height: 1, color: AppColors.border),
      itemBuilder: (_, index) => _BasinTile(
        basin: homeFirst[index],
        isHome: isHome(homeFirst[index]),
        onTap: () => onOpen(homeFirst[index]),
      ),
    );
  }
}

class _BasinTile extends StatelessWidget {
  const _BasinTile({required this.basin, required this.isHome, required this.onTap});

  final Basin basin;
  final bool isHome;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => ListTile(
    onTap: onTap,
    leading: _probability(),
    title: Row(
      children: [
        Flexible(
          child: Text(
            basin.name,
            overflow: TextOverflow.ellipsis,
            style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 15),
          ),
        ),
        if (isHome) const _HomeTag(),
      ],
    ),
    subtitle: Text(
      '${basin.country} · ${basin.level.label} risk',
      style: const TextStyle(color: AppColors.textMuted, fontSize: 13),
    ),
    trailing: const Icon(Icons.chevron_right, color: AppColors.textMuted),
  );

  Widget _probability() {
    final color = AppColors.risk(basin.level);
    final probability = basin.floodProbability;
    return Container(
      width: 40,
      height: 40,
      alignment: Alignment.center,
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.12),
        shape: BoxShape.circle,
        border: Border.all(color: color, width: 1.5),
      ),
      child: Text(
        probability == null ? '—' : '${(probability * 100).toStringAsFixed(0)}%',
        style: TextStyle(
          color: color,
          fontFamily: AppFonts.mono,
          fontWeight: FontWeight.w600,
          fontSize: 12,
        ),
      ),
    );
  }
}

class _HomeTag extends StatelessWidget {
  const _HomeTag();

  @override
  Widget build(BuildContext context) => Container(
    margin: const EdgeInsets.only(left: 8),
    padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 2),
    decoration: BoxDecoration(
      color: AppColors.accent.withValues(alpha: 0.10),
      borderRadius: BorderRadius.circular(4),
    ),
    child: const Text(
      'HOME',
      style: TextStyle(
        color: AppColors.accent,
        fontSize: 10,
        fontWeight: FontWeight.w700,
        letterSpacing: 0.5,
      ),
    ),
  );
}
