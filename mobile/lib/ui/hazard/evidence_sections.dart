import 'package:flutter/material.dart';

import '../../models/hazard_profile.dart';
import '../../models/risk_level.dart';
import '../shared/actions.dart';
import '../shared/section_title.dart';
import '../shared/wording.dart';
import '../theme.dart';

/// The measurements behind the level.
class IndicatorSection extends StatelessWidget {
  const IndicatorSection(this.indicators, {super.key});

  final List<Indicator> indicators;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(top: 24),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        const SectionTitle('What this is based on'),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [for (final indicator in indicators) ..._reading(indicator)],
            ),
          ),
        ),
      ],
    ),
  );

  static List<Widget> _reading(Indicator indicator) => [
    Text(
      indicator.label.toUpperCase(),
      style: const TextStyle(fontSize: 11, letterSpacing: 0.4, color: AppColors.textMuted),
    ),
    Text(indicator.value, style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w600)),
    if (indicator.detail case final detail?)
      Text(detail, style: const TextStyle(fontSize: 12.5, color: AppColors.textSecondary)),
    const SizedBox(height: 10),
  ];
}

/// What happened nearby, newest first.
class EventSection extends StatelessWidget {
  const EventSection(this.events, {super.key});

  final List<HazardEvent> events;

  @override
  Widget build(BuildContext context) {
    final longAgo = DateTime(0);
    final newestFirst = [...events]
      ..sort((a, b) => (b.occurredAt ?? longAgo).compareTo(a.occurredAt ?? longAgo));
    return Padding(
      padding: const EdgeInsets.only(top: 16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          const SectionTitle('Recent events, newest first'),
          Card(child: Column(children: [for (final event in newestFirst) _EventRow(event)])),
        ],
      ),
    );
  }
}

class _EventRow extends StatelessWidget {
  const _EventRow(this.event);

  final HazardEvent event;

  @override
  Widget build(BuildContext context) {
    final url = event.url;
    final occurredAt = event.occurredAt;
    return ListTile(
      onTap: url == null ? null : () => openLink(url),
      leading: _magnitude(
        isRecent: occurredAt != null && DateTime.now().difference(occurredAt).inHours < 24,
      ),
      title: Text(event.title),
      subtitle: Text(
        [
          if (occurredAt != null) timeAgo(occurredAt),
          if (event.distanceKm case final distance?) '${distance.round()} km away',
          if (event.depthKm case final depth?) '${depth.round()} km deep',
        ].join(' · '),
      ),
    );
  }

  Widget _magnitude({required bool isRecent}) {
    final magnitude = event.magnitude;
    return Container(
      width: 48,
      padding: const EdgeInsets.symmetric(vertical: 4),
      alignment: Alignment.center,
      decoration: BoxDecoration(
        color: isRecent ? AppColors.riskHigh.withValues(alpha: 0.14) : AppColors.bgSecondary,
        borderRadius: BorderRadius.circular(4),
      ),
      child: Text(
        magnitude == null ? '•' : 'M${magnitude.toStringAsFixed(1)}',
        style: TextStyle(
          fontWeight: FontWeight.w700,
          color: isRecent ? AppColors.riskText(RiskLevel.high) : AppColors.textPrimary,
        ),
      ),
    );
  }
}

/// Who measured it.
class SourceSection extends StatelessWidget {
  const SourceSection(this.sources, {super.key});

  final List<String> sources;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(top: 16),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const SectionTitle('Where this comes from'),
        for (final source in sources)
          Padding(
            padding: const EdgeInsets.only(bottom: 4),
            child: Text(
              '• $source',
              style: const TextStyle(fontSize: 13, color: AppColors.textSecondary),
            ),
          ),
      ],
    ),
  );
}
