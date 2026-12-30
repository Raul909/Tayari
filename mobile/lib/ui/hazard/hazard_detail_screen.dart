import 'package:flutter/material.dart';

import '../../models/hazard_profile.dart';
import '../../models/place.dart';
import '../shared/hazard_icon.dart';
import '../shared/hazard_meta.dart';
import '../shared/risk_badge.dart';
import '../theme.dart';
import 'advice_section.dart';
import 'evidence_sections.dart';
import 'high_ground_card.dart';

/// Hazards that higher ground is safe from.
const _escapedUphill = {'flood', 'tsunami'};

/// One hazard at one place: what to do first, then what it is based on.
///
/// The advice leads because it is the reason someone opened this. The
/// measurements that justify it follow, for anyone who wants to check.
class HazardDetailScreen extends StatelessWidget {
  const HazardDetailScreen({
    super.key,
    required this.risk,
    required this.place,
    required this.languages,
  });

  final HazardRisk risk;
  final Place place;

  /// The languages advice for this place can be written in.
  final List<String> languages;

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: Text(hazardMeta(risk.hazard).label)),
    body: ListView(
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 32),
      children: [
        _Heading(risk),
        const SizedBox(height: 20),
        AdviceSection(risk: risk, place: place, languages: languages),
        if (_escapedUphill.contains(risk.hazard)) HighGroundCard(place: place, hazard: risk.hazard),
        if (risk.indicators.isNotEmpty) IndicatorSection(risk.indicators),
        if (risk.events.isNotEmpty) EventSection(risk.events),
        if (risk.sources.isNotEmpty) SourceSection(risk.sources),
      ],
    ),
  );
}

/// How serious it is, how fast it comes, and what is happening.
class _Heading extends StatelessWidget {
  const _Heading(this.risk);

  final HazardRisk risk;

  @override
  Widget build(BuildContext context) {
    final summary = risk.summary;
    final leadTime = risk.leadTime;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            HazardIcon(risk.hazard, size: 28),
            const SizedBox(width: 12),
            RiskBadge(risk.level),
            const SizedBox(width: 8),
            Text(
              kOnsetLabels[risk.onset] ?? '',
              style: const TextStyle(color: AppColors.textSecondary),
            ),
          ],
        ),
        const SizedBox(height: 12),
        Text(
          risk.headline,
          style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w600, height: 1.35),
        ),
        if (summary != null) ...[
          const SizedBox(height: 6),
          Text(summary, style: const TextStyle(color: AppColors.textSecondary, height: 1.5)),
        ],
        if (leadTime != null) ...[
          const SizedBox(height: 8),
          Text(
            'Warning time: $leadTime',
            style: const TextStyle(fontSize: 13, color: AppColors.textMuted),
          ),
        ],
      ],
    );
  }
}
