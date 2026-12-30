import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../models/high_ground.dart';
import '../../models/place.dart';
import '../../providers/api_providers.dart';
import '../shared/actions.dart';
import '../shared/bordered_card.dart';
import '../theme.dart';

/// "Move to higher ground", made concrete: which way, how far, and a walking
/// route. Not there at all when it cannot be worked out.
class HighGroundCard extends ConsumerStatefulWidget {
  const HighGroundCard({super.key, required this.place, required this.hazard});

  final Place place;
  final String hazard;

  @override
  ConsumerState<HighGroundCard> createState() => _HighGroundCardState();
}

class _HighGroundCardState extends ConsumerState<HighGroundCard> {
  late final Future<HighGround> _answer = ref
      .read(hazardApiProvider)
      .highGround(widget.place, widget.hazard);

  @override
  Widget build(BuildContext context) => FutureBuilder<HighGround>(
    future: _answer,
    builder: (context, snapshot) {
      if (snapshot.hasError) return const SizedBox.shrink();
      final ground = snapshot.data;
      return Padding(
        padding: const EdgeInsets.only(top: 16),
        child: BorderedCard(
          radius: 4,
          padding: const EdgeInsets.all(14),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text(
                'Nearest higher ground',
                style: TextStyle(fontSize: 15, fontWeight: FontWeight.w700),
              ),
              const SizedBox(height: 6),
              if (ground == null)
                const Text(
                  'Checking the terrain around you…',
                  style: TextStyle(color: AppColors.textMuted),
                )
              else
                ..._found(ground),
            ],
          ),
        ),
      );
    },
  );

  static List<Widget> _found(HighGround ground) => [
    if (ground.isAlreadyHigh)
      Text(
        'This spot is about ${ground.elevationM} m above sea level, above the '
        '${ground.neededM} m that tsunami guidance asks for. If a warning is issued, '
        'stay away from the shore.',
        style: const TextStyle(height: 1.45),
      ),
    if (ground.target case final target?) ...[
      Text.rich(
        TextSpan(
          children: [
            TextSpan(
              text: '${target.distanceKm} km ${target.direction}',
              style: const TextStyle(fontWeight: FontWeight.w700),
            ),
            TextSpan(
              text:
                  ', about ${target.gainM} m higher '
                  '(${target.elevationM} m above sea level).',
            ),
          ],
        ),
        style: const TextStyle(fontSize: 15, height: 1.45),
      ),
      const SizedBox(height: 10),
      FilledButton.icon(
        onPressed: () => openLink(target.directionsUrl),
        icon: const Icon(Icons.directions_walk, size: 18),
        label: const Text('Walking directions'),
      ),
    ],
    const SizedBox(height: 8),
    Text(
      ground.note,
      style: const TextStyle(fontSize: 12, color: AppColors.textMuted, height: 1.4),
    ),
  ];
}
