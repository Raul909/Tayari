import 'package:flutter/material.dart';

import '../../models/advice.dart';
import '../../models/risk_level.dart';
import '../../models/user_prefs.dart';
import '../shared/bordered_card.dart';
import '../shared/wording.dart';
import '../theme.dart';
import 'listen_button.dart';

/// Advice as written: the title, what is happening, the steps to take, and who
/// or what wrote it.
class AdvicePanel extends StatelessWidget {
  const AdvicePanel({super.key, required this.advice, required this.level, this.country});

  final Advice advice;
  final RiskLevel level;

  /// The two-letter code of the place's country, for the accent it is read in.
  final String? country;

  @override
  Widget build(BuildContext context) {
    final readsRightToLeft = kRtlLanguages.contains(advice.language);
    return Directionality(
      textDirection: readsRightToLeft ? TextDirection.rtl : TextDirection.ltr,
      child: BorderedCard.risk(
        level,
        radius: 4,
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Expanded(
                  child: Text(
                    advice.title,
                    style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
                  ),
                ),
                const SizedBox(width: 8),
                ListenButton(
                  language: advice.language,
                  country: country,
                  speech: advice.speech,
                  parts: [advice.title, advice.body, ...advice.actions],
                ),
              ],
            ),
            const SizedBox(height: 6),
            Text(advice.body, style: const TextStyle(height: 1.5)),
            for (final action in advice.actions) _Step(action),
            if (advice.language != advice.requestedLanguage) ...[
              const SizedBox(height: 10),
              Text(
                languageFallbackNote(
                  requested: advice.requestedLanguage,
                  delivered: advice.language,
                ),
                style: const TextStyle(fontSize: 12, color: AppColors.textSecondary),
              ),
            ],
            const SizedBox(height: 10),
            Text(
              advice.isAiGenerated
                  ? 'Written by AI from the readings below. AI can make mistakes — '
                        'the readings and official sources are the record.'
                  : 'Standard safety guidance written by people.',
              style: const TextStyle(fontSize: 11.5, color: AppColors.textMuted),
            ),
          ],
        ),
      ),
    );
  }
}

class _Step extends StatelessWidget {
  const _Step(this.text);

  final String text;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(top: 8),
    child: Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const Padding(
          padding: EdgeInsets.only(top: 2),
          child: Icon(Icons.check_circle_outline, size: 18, color: AppColors.accent),
        ),
        const SizedBox(width: 8),
        Expanded(child: Text(text, style: const TextStyle(height: 1.4))),
      ],
    ),
  );
}
