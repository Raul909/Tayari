import 'package:flutter/material.dart';

import '../../models/place.dart';
import '../theme.dart';

const _examples = [
  Place(latitude: 4.74, longitude: 45.2, name: 'Beledweyne', country: 'Somalia', countryCode: 'so'),
  Place(
    latitude: -1.2864,
    longitude: 36.8172,
    name: 'Nairobi',
    country: 'Kenya',
    countryCode: 'ke',
  ),
  Place(
    latitude: -6.2088,
    longitude: 106.8456,
    name: 'Jakarta',
    country: 'Indonesia',
    countryCode: 'id',
  ),
  Place(
    latitude: 14.5995,
    longitude: 120.9842,
    name: 'Manila',
    country: 'Philippines',
    countryCode: 'ph',
  ),
];

/// What My area says before anyone has chosen a place.
class MyAreaIntro extends StatelessWidget {
  const MyAreaIntro({super.key, required this.onPick});

  final ValueChanged<Place> onPick;

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      const Text(
        'What could affect where you are?',
        style: TextStyle(fontSize: 22, fontWeight: FontWeight.w600),
      ),
      const SizedBox(height: 8),
      const Text(
        'Tayari checks nine hazards — floods, earthquakes, tsunami, volcanoes, storms, '
        'heat, wildfire, drought and landslides — against live data, then tells you '
        'what to do about the ones that matter.',
        style: TextStyle(color: AppColors.textSecondary, height: 1.5),
      ),
      const SizedBox(height: 14),
      const Text(
        'Or try one of these:',
        style: TextStyle(fontSize: 12.5, color: AppColors.textMuted),
      ),
      const SizedBox(height: 8),
      Wrap(
        spacing: 8,
        runSpacing: 8,
        children: [
          for (final place in _examples)
            ActionChip(label: Text(place.name!), onPressed: () => onPick(place)),
        ],
      ),
    ],
  );
}

/// Grey boxes where the summary and the hazards will be.
class LoadingHazards extends StatelessWidget {
  const LoadingHazards({super.key});

  @override
  Widget build(BuildContext context) => Column(
    children: [
      for (final height in const [96.0, 72.0, 72.0, 72.0])
        Container(
          height: height,
          margin: const EdgeInsets.only(bottom: 8),
          decoration: BoxDecoration(
            color: AppColors.bgSecondary,
            borderRadius: BorderRadius.circular(10),
          ),
        ),
      const Text('Checking nine hazards…', style: TextStyle(color: AppColors.textMuted)),
    ],
  );
}

/// Why a place could not be checked, with a way to try again.
class LoadingProblem extends StatelessWidget {
  const LoadingProblem(this.message, {super.key, this.onRetry});

  final String message;
  final VoidCallback? onRetry;

  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.fromLTRB(14, 10, 8, 10),
    decoration: BoxDecoration(
      color: AppColors.riskHigh.withValues(alpha: 0.08),
      borderRadius: BorderRadius.circular(8),
      border: const Border(left: BorderSide(color: AppColors.riskHigh, width: 3)),
    ),
    child: Row(
      children: [
        Expanded(child: Text(message, style: const TextStyle(fontSize: 13.5))),
        if (onRetry != null) TextButton(onPressed: onRetry, child: const Text('Retry')),
      ],
    ),
  );
}
