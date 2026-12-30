import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../models/basin.dart';
import '../../models/forecast.dart';
import '../../models/user_prefs.dart';
import '../../providers/basin_provider.dart';
import '../../providers/prefs_provider.dart';
import '../reports/new_report_screen.dart';
import '../shared/actions.dart';
import '../shared/bordered_card.dart';
import '../shared/section_title.dart';
import '../theme.dart';
import 'basin_advice.dart';
import 'discharge_chart.dart';
import 'forecast_figures.dart';

/// The flood forecast for one basin, from the copy on the phone, refreshed as
/// the screen opens and whenever the role or the language changes.
class BasinDetailScreen extends ConsumerStatefulWidget {
  const BasinDetailScreen({super.key, required this.basin});

  final Basin basin;

  @override
  ConsumerState<BasinDetailScreen> createState() => _BasinDetailScreenState();
}

class _BasinDetailScreenState extends ConsumerState<BasinDetailScreen> {
  late String _role;
  late String _language;
  bool _syncing = false;

  @override
  void initState() {
    super.initState();
    final prefs = ref.read(userPrefsProvider);
    _role = prefs.role;
    // The person's own language may not be one this basin is written in.
    final offered = languageOptionsForBasin(widget.basin.basinId).map((option) => option.value);
    _language = offered.contains(prefs.language) ? prefs.language : offered.first;
    WidgetsBinding.instance.addPostFrameCallback((_) => _sync());
  }

  Future<void> _sync() async {
    setState(() => _syncing = true);
    try {
      final sync = await ref.read(basinSyncProvider.future);
      await sync.syncForecast(widget.basin.basinId, role: _role, language: _language);
    } finally {
      if (mounted) setState(() => _syncing = false);
    }
  }

  // Choices made here are remembered as the person's own.

  void _setRole(String role) {
    _role = role;
    ref.read(userPrefsProvider.notifier).setRole(role);
    _sync();
  }

  void _setLanguage(String language) {
    _language = language;
    ref.read(userPrefsProvider.notifier).setLanguage(language);
    _sync();
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(
      title: Text(widget.basin.name),
      actions: [
        IconButton(
          icon: const Icon(Icons.add_a_photo_outlined),
          tooltip: 'Report from the field',
          onPressed: () => openScreen(context, NewReportScreen(basinId: widget.basin.basinId)),
        ),
      ],
    ),
    body: ref
        .watch(forecastStreamProvider(widget.basin.basinId))
        .when(
          data: (forecast) => forecast == null ? _noForecast() : _forecast(forecast),
          loading: () => const _CenteredMessage('Loading…'),
          error: (_, _) => const _CenteredMessage(
            'Something went wrong loading this basin.',
            icon: Icons.error_outline,
          ),
        ),
  );

  Widget _noForecast() => _syncing
      ? const _CenteredMessage('Loading forecast…')
      : const _CenteredMessage(
          'No forecast cached yet.\nConnect to the internet and refresh.',
          icon: Icons.cloud_off_outlined,
        );

  Widget _forecast(Forecast forecast) => SingleChildScrollView(
    padding: const EdgeInsets.fromLTRB(16, 16, 16, 56),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        ForecastRiskCard(forecast),
        const SizedBox(height: 24),
        const SectionTitle('River discharge (7-day trend)', gap: 12),
        BorderedCard(child: SizedBox(height: 180, child: DischargeChart(forecast))),
        const SizedBox(height: 24),
        const SectionTitle('Impact assessment', gap: 12),
        ForecastImpact(forecast),
        const SizedBox(height: 24),
        const SectionTitle('Advisory', gap: 10),
        BasinAdvice(
          forecast: forecast,
          role: _role,
          language: _language,
          isLoading: _syncing,
          onRoleChanged: _setRole,
          onLanguageChanged: _setLanguage,
        ),
      ],
    ),
  );
}

/// A message instead of the forecast: with an icon, or a spinner while waiting.
class _CenteredMessage extends StatelessWidget {
  const _CenteredMessage(this.text, {this.icon});

  final String text;
  final IconData? icon;

  @override
  Widget build(BuildContext context) => Center(
    child: Padding(
      padding: const EdgeInsets.all(32),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (icon == null)
            const CircularProgressIndicator()
          else
            Icon(icon, size: 40, color: AppColors.textMuted),
          const SizedBox(height: 16),
          Text(
            text,
            textAlign: TextAlign.center,
            style: const TextStyle(color: AppColors.textSecondary),
          ),
        ],
      ),
    ),
  );
}
