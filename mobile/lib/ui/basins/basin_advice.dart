import 'package:flutter/material.dart';

import '../../models/forecast.dart';
import '../../models/user_prefs.dart';
import '../shared/bordered_card.dart';
import '../shared/preference_dropdowns.dart';
import '../shared/wording.dart';
import '../theme.dart';
import 'advisory_chat.dart';

/// The advice in a basin's forecast, for the chosen role and language, and
/// questions about it.
class BasinAdvice extends StatelessWidget {
  const BasinAdvice({
    super.key,
    required this.forecast,
    required this.role,
    required this.language,
    required this.isLoading,
    required this.onRoleChanged,
    required this.onLanguageChanged,
  });

  static const _dropdownPadding = EdgeInsets.symmetric(horizontal: 12, vertical: 6);

  final Forecast forecast;
  final String role;
  final String language;
  final bool isLoading;
  final ValueChanged<String> onRoleChanged;
  final ValueChanged<String> onLanguageChanged;

  @override
  Widget build(BuildContext context) {
    final text = forecast.getAdvisory(language, role);
    final delivered = forecast.getAdvisoryLanguage(language, role);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            Expanded(
              child: RoleDropdown(
                value: role,
                label: 'Audience',
                contentPadding: _dropdownPadding,
                onChanged: onRoleChanged,
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: LanguageDropdown(
                value: language,
                label: 'Language',
                languages: languageOptionsForBasin(forecast.basinId),
                contentPadding: _dropdownPadding,
                onChanged: onLanguageChanged,
              ),
            ),
          ],
        ),
        const SizedBox(height: 12),
        if (delivered != null && delivered != language) ...[
          _FallbackNote(languageFallbackNote(requested: language, delivered: delivered)),
          const SizedBox(height: 8),
        ],
        BorderedCard.risk(
          forecast.level,
          child: Directionality(
            textDirection: _isArabicScript(text) ? TextDirection.rtl : TextDirection.ltr,
            child: Text(text ?? _placeholder, style: const TextStyle(fontSize: 15, height: 1.55)),
          ),
        ),
        if (text != null) ...[
          const SizedBox(height: 8),
          const _AiNote(),
          const SizedBox(height: 8),
          // Keyed, so the conversation starts over with different advice.
          AdvisoryChat(
            key: ValueKey('${role}_$language'),
            basinId: forecast.basinId,
            role: role,
            language: language,
          ),
        ],
      ],
    );
  }

  String get _placeholder => isLoading
      ? 'Fetching the advisory…'
      : 'This advisory is not cached offline for the selected '
            'language and audience yet. Connect and it will download.';

  /// From the text itself, not the chosen language: it may have been written
  /// in another one, and older saved advice does not say which.
  static bool _isArabicScript(String? text) => RegExp(r'[؀-ۿ]').hasMatch(text ?? '');
}

class _FallbackNote extends StatelessWidget {
  const _FallbackNote(this.text);

  final String text;

  @override
  Widget build(BuildContext context) => BorderedCard(
    color: AppColors.riskModerate.withValues(alpha: 0.10),
    borderColor: AppColors.riskModerate.withValues(alpha: 0.35),
    padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
    child: Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const Icon(Icons.translate, size: 15, color: AppColors.riskModerate),
        const SizedBox(width: 8),
        Expanded(
          child: Text(
            text,
            style: const TextStyle(fontSize: 12.5, color: AppColors.textSecondary, height: 1.4),
          ),
        ),
      ],
    ),
  );
}

class _AiNote extends StatelessWidget {
  const _AiNote();

  @override
  Widget build(BuildContext context) => const Row(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      Icon(Icons.auto_awesome, size: 13, color: AppColors.textMuted),
      SizedBox(width: 6),
      Expanded(
        child: Text(
          'AI-generated advisory — AI can make mistakes. Verify '
          'critical details with official sources before acting.',
          style: TextStyle(
            fontSize: 11,
            fontStyle: FontStyle.italic,
            color: AppColors.textMuted,
            height: 1.4,
          ),
        ),
      ),
    ],
  );
}
