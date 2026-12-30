import 'package:flutter/material.dart';

import '../../models/hazard_profile.dart';
import '../shared/hazard_icon.dart';
import '../shared/hazard_meta.dart';
import '../shared/risk_badge.dart';
import '../theme.dart';

/// One hazard in the list for a place; opens what to do about it.
class HazardTile extends StatelessWidget {
  const HazardTile({super.key, required this.risk, required this.onTap});

  final HazardRisk risk;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => Card(
    margin: const EdgeInsets.only(bottom: 8),
    child: InkWell(
      borderRadius: BorderRadius.circular(10),
      onTap: onTap,
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            HazardIcon(risk.hazard),
            const SizedBox(width: 12),
            Expanded(child: _details()),
            const Icon(Icons.chevron_right, color: AppColors.textMuted),
          ],
        ),
      ),
    ),
  );

  Widget _details() => Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      Row(
        children: [
          Expanded(
            child: Text(
              hazardMeta(risk.hazard).label,
              style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 15),
            ),
          ),
          RiskBadge(risk.level),
        ],
      ),
      const SizedBox(height: 3),
      Text(risk.headline, style: const TextStyle(color: AppColors.textSecondary, height: 1.35)),
      const SizedBox(height: 4),
      Text(
        [
          kOnsetLabels[risk.onset] ?? risk.onset,
          if (risk.isExposedButQuiet) 'Exposed area, quiet right now',
        ].join(' · '),
        style: const TextStyle(fontSize: 12, color: AppColors.textMuted),
      ),
    ],
  );
}
