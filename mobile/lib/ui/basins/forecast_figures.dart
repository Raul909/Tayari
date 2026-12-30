import 'package:flutter/material.dart';

import '../../models/forecast.dart';
import '../shared/bordered_card.dart';
import '../shared/wording.dart';
import '../theme.dart';

/// The flood risk of a basin: its level, how likely, and how soon.
class ForecastRiskCard extends StatelessWidget {
  const ForecastRiskCard(this.forecast, {super.key});

  final Forecast forecast;

  @override
  Widget build(BuildContext context) {
    final color = AppColors.risk(forecast.level);
    final days = forecast.thresholdExceedanceDays;
    return BorderedCard.risk(
      forecast.level,
      padding: const EdgeInsets.all(20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    forecast.level.code,
                    style: TextStyle(color: color, fontSize: 22, fontWeight: FontWeight.w700),
                  ),
                  const Text('Flood risk level', style: TextStyle(color: AppColors.textSecondary)),
                ],
              ),
              Text(
                '${(forecast.probability * 100).toStringAsFixed(0)}%',
                style: TextStyle(
                  color: color,
                  fontFamily: AppFonts.mono,
                  fontSize: 30,
                  fontWeight: FontWeight.w700,
                ),
              ),
            ],
          ),
          const SizedBox(height: 10),
          Text(
            days == null
                ? 'No threshold exceedance expected in the next 7 days.'
                : 'Flood threshold may be crossed in ${plural(days, 'day')}.',
            style: const TextStyle(color: AppColors.textSecondary, fontSize: 13),
          ),
        ],
      ),
    );
  }
}

/// How many people, schools and health facilities a flood would reach.
class ForecastImpact extends StatelessWidget {
  const ForecastImpact(this.forecast, {super.key});

  final Forecast forecast;

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      Row(
        children: [
          _Figure(Icons.people_outline, 'People', forecast.peopleAtRisk),
          const SizedBox(width: 10),
          _Figure(Icons.school_outlined, 'Schools', forecast.schoolsAtRisk),
          const SizedBox(width: 10),
          _Figure(Icons.local_hospital_outlined, 'Health', forecast.clinicsAtRisk),
        ],
      ),
      const SizedBox(height: 8),
      const Text(
        'Modeled estimates from population & infrastructure data — '
        'not a live headcount.',
        style: TextStyle(color: AppColors.textMuted, fontSize: 11, fontStyle: FontStyle.italic),
      ),
    ],
  );
}

class _Figure extends StatelessWidget {
  const _Figure(this.icon, this.label, this.count);

  final IconData icon;
  final String label;
  final int count;

  @override
  Widget build(BuildContext context) => Expanded(
    child: BorderedCard(
      color: AppColors.surfaceSunken,
      padding: const EdgeInsets.symmetric(vertical: 16),
      child: Column(
        children: [
          Icon(icon, size: 26, color: AppColors.textSecondary),
          const SizedBox(height: 8),
          Text(
            withThousands(count),
            style: const TextStyle(
              fontFamily: AppFonts.mono,
              fontSize: 18,
              fontWeight: FontWeight.w700,
            ),
          ),
          Text(label, style: const TextStyle(color: AppColors.textMuted, fontSize: 12)),
        ],
      ),
    ),
  );
}
