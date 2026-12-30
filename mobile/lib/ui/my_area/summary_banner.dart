import 'package:flutter/material.dart';

import '../../models/hazard_profile.dart';
import '../../models/place.dart';
import '../shared/bordered_card.dart';
import '../shared/hazard_meta.dart';
import '../shared/spinner.dart';
import '../shared/wording.dart';
import '../theme.dart';
import 'save_place_button.dart';

/// The answer for a place in a few words, and the first thing to do about it.
class SummaryBanner extends StatelessWidget {
  const SummaryBanner({
    super.key,
    required this.place,
    required this.profile,
    required this.isUpdating,
    required this.onOpen,
  });

  final Place place;
  final HazardProfile profile;
  final bool isUpdating;
  final ValueChanged<HazardRisk> onOpen;

  @override
  Widget build(BuildContext context) {
    final level = profile.overallRisk;
    final top = profile.topHazard;
    final assessedAt = profile.assessedAt;
    return Semantics(
      liveRegion: true,
      child: BorderedCard.risk(
        level,
        radius: 4,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    level.answer,
                    style: TextStyle(
                      fontSize: 22,
                      fontWeight: FontWeight.w700,
                      color: AppColors.riskText(level),
                    ),
                  ),
                ),
                if (isUpdating) const Spinner(size: 16),
              ],
            ),
            const SizedBox(height: 6),
            Text(profile.headline, style: const TextStyle(fontSize: 15, height: 1.45)),
            const SizedBox(height: 10),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                if (top != null) _WhatToDoButton(hazard: top.hazard, onPressed: () => onOpen(top)),
                SavePlaceButton(place),
              ],
            ),
            if (assessedAt != null) ...[
              const SizedBox(height: 8),
              Text(
                'Updated ${timeAgo(assessedAt)}',
                style: const TextStyle(fontSize: 12, color: AppColors.textMuted),
              ),
            ],
            if (profile.isPartial) ...[
              const SizedBox(height: 4),
              const Text(
                'Some data feeds did not respond, so a hazard may be missing.',
                style: TextStyle(fontSize: 12, color: AppColors.textSecondary),
              ),
            ],
          ],
        ),
      ),
    );
  }
}

class _WhatToDoButton extends StatelessWidget {
  const _WhatToDoButton({required this.hazard, required this.onPressed});

  final String hazard;
  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) => FilledButton(
    onPressed: onPressed,
    child: Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Flexible(child: Text('What to do about ${hazardMeta(hazard).short.toLowerCase()}')),
        const SizedBox(width: 6),
        const Icon(Icons.arrow_forward, size: 18),
      ],
    ),
  );
}
