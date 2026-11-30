import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../services/account_api.dart';
import '../../services/hazard_api.dart';
import '../theme.dart';

/// "Move to higher ground", made concrete: which way, how far, and a walking
/// route. Shown on the flood and tsunami screens (GET /api/places/high-ground).
class HighGroundCard extends StatefulWidget {
  const HighGroundCard({super.key, required this.place, required this.hazard});
  final Place place;
  final String hazard;

  @override
  State<HighGroundCard> createState() => _HighGroundCardState();
}

class _HighGroundCardState extends State<HighGroundCard> {
  Map<String, dynamic>? _data;
  bool _failed = false;

  @override
  void initState() {
    super.initState();
    AccountApi().highGround(widget.place, widget.hazard).then((d) {
      if (mounted) setState(() => _data = d);
    }).catchError((_) {
      if (mounted) setState(() => _failed = true);
    });
  }

  Future<void> _open(String? url) async {
    if (url == null) return;
    await launchUrl(Uri.parse(url), mode: LaunchMode.externalApplication);
  }

  @override
  Widget build(BuildContext context) {
    if (_failed) return const SizedBox.shrink();
    final data = _data;
    final target = data?['target'] as Map?;

    return Container(
      margin: const EdgeInsets.only(top: 16),
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: AppColors.surface,
        border: Border.all(color: AppColors.border),
        borderRadius: BorderRadius.circular(4),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text('Nearest higher ground', style: TextStyle(fontSize: 15, fontWeight: FontWeight.w700)),
          const SizedBox(height: 6),
          if (data == null)
            const Text('Checking the terrain around you…', style: TextStyle(color: AppColors.textMuted)),
          if (data != null && data['already_high'] == true)
            Text(
              'This spot is about ${data['elevation_m']} m above sea level, above the ${data['needed_m']} m '
              'that tsunami guidance asks for. If a warning is issued, stay away from the shore.',
              style: const TextStyle(height: 1.45),
            ),
          if (target != null) ...[
            Text.rich(
              TextSpan(children: [
                TextSpan(
                  text: '${target['distance_km']} km ${target['direction']}',
                  style: const TextStyle(fontWeight: FontWeight.w700),
                ),
                TextSpan(
                    text: ', about ${target['gain_m']} m higher (${target['elevation_m']} m above sea level).'),
              ]),
              style: const TextStyle(fontSize: 15, height: 1.45),
            ),
            const SizedBox(height: 10),
            FilledButton.icon(
              onPressed: () => _open(target['directions_url'] as String?),
              icon: const Icon(Icons.directions_walk, size: 18),
              label: const Text('Walking directions'),
            ),
          ],
          if (data != null) ...[
            const SizedBox(height: 8),
            Text(data['note'] as String? ?? '',
                style: const TextStyle(fontSize: 12, color: AppColors.textMuted, height: 1.4)),
          ],
        ],
      ),
    );
  }
}
