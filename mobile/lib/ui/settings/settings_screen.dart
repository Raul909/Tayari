import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../models/basin.dart';
import '../../models/user_prefs.dart';
import '../../providers/basin_provider.dart';
import '../../providers/prefs_provider.dart';
import '../feedback/feedback_sheet.dart';
import '../shared/bordered_card.dart';
import '../shared/preference_dropdowns.dart';
import '../shared/section_title.dart';
import '../theme.dart';

/// Where the owner sets their personal choices once. Everything the app shows —
/// alerts, stats, and advice — then defaults to these until they change them.
class SettingsScreen extends ConsumerWidget {
  const SettingsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final prefs = ref.watch(userPrefsProvider);
    final notifier = ref.read(userPrefsProvider.notifier);

    return Scaffold(
      appBar: AppBar(title: const Text('My settings')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          const SectionTitle('Who advice is written for'),
          BorderedCard(
            child: RoleDropdown(
              // A new key when the account's choice arrives, to show it.
              key: ValueKey(prefs.role),
              value: prefs.role,
              label: 'My role',
              onChanged: notifier.setRole,
            ),
          ),
          const SizedBox(height: 20),
          const SectionTitle('Language for alerts & advice'),
          BorderedCard(
            child: LanguageDropdown(
              key: ValueKey(prefs.language),
              value: prefs.language,
              label: 'My language',
              onChanged: notifier.setLanguage,
            ),
          ),
          const SizedBox(height: 20),
          const SectionTitle('My home basin', gap: 4),
          const Text(
            'Pinned to the top of the list so it is one tap away.',
            style: TextStyle(color: AppColors.textMuted, fontSize: 13),
          ),
          const SizedBox(height: 8),
          const BorderedCard(child: _HomeBasinDropdown()),
          const SizedBox(height: 28),
          Text(
            'Advisories will be written for a '
            '${UserPrefs.roleLabel(prefs.role).toLowerCase()} in '
            '${languageOption(prefs.language).label}. '
            'These choices stay on this phone.',
            style: const TextStyle(color: AppColors.textSecondary, fontSize: 13, height: 1.5),
          ),
          const SizedBox(height: 28),
          const SectionTitle('Help us improve'),
          BorderedCard(
            child: ListTile(
              contentPadding: EdgeInsets.zero,
              leading: const Icon(Icons.feedback_outlined, color: AppColors.accent),
              title: const Text('Send feedback'),
              subtitle: const Text(
                'Rate the app and tell us what to improve.',
                style: TextStyle(color: AppColors.textMuted, fontSize: 13),
              ),
              trailing: const Icon(Icons.chevron_right, color: AppColors.textMuted),
              onTap: () => showFeedbackSheet(context),
            ),
          ),
        ],
      ),
    );
  }
}

class _HomeBasinDropdown extends ConsumerWidget {
  const _HomeBasinDropdown();

  @override
  Widget build(BuildContext context, WidgetRef ref) => ref
      .watch(basinsStreamProvider)
      .when(
        data: (basins) => basins.isEmpty
            ? const Text(
                'No basins synced yet. Connect to the internet, then set '
                'your home basin here.',
                style: TextStyle(color: AppColors.textMuted),
              )
            : _dropdown(ref, basins),
        loading: () => const Padding(
          padding: EdgeInsets.symmetric(vertical: 8),
          child: LinearProgressIndicator(),
        ),
        error: (_, _) =>
            const Text('Could not load basins.', style: TextStyle(color: AppColors.riskHigh)),
      );

  Widget _dropdown(WidgetRef ref, List<Basin> basins) {
    final home = ref.watch(userPrefsProvider).homeBasinId;
    final isListed = basins.any((basin) => basin.basinId == home);
    return DropdownButtonFormField<String>(
      initialValue: isListed ? home : null,
      isExpanded: true,
      decoration: const InputDecoration(labelText: 'Home basin'),
      items: [
        const DropdownMenuItem(child: Text('None')),
        for (final basin in basins)
          DropdownMenuItem(value: basin.basinId, child: Text('${basin.name} · ${basin.country}')),
      ],
      onChanged: ref.read(userPrefsProvider.notifier).setHomeBasin,
    );
  }
}
