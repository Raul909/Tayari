import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../models/advice.dart';
import '../../models/hazard_profile.dart';
import '../../models/place.dart';
import '../../models/user_prefs.dart';
import '../../providers/api_providers.dart';
import '../../providers/prefs_provider.dart';
import '../shared/preference_dropdowns.dart';
import '../shared/section_title.dart';
import '../theme.dart';
import 'advice_panel.dart';

/// "What to do": the advice for one hazard, for the kind of reader and in the
/// language chosen here. Starts from the person's own settings.
class AdviceSection extends ConsumerStatefulWidget {
  const AdviceSection({
    super.key,
    required this.risk,
    required this.place,
    required this.languages,
  });

  final HazardRisk risk;
  final Place place;
  final List<String> languages;

  @override
  ConsumerState<AdviceSection> createState() => _AdviceSectionState();
}

class _AdviceSectionState extends ConsumerState<AdviceSection> {
  late String _role;
  late String _language;
  Advice? _advice;
  bool _loading = true;
  bool _failed = false;

  /// Which request is the latest, so a slow answer for an earlier choice is
  /// dropped.
  int _request = 0;

  @override
  void initState() {
    super.initState();
    final prefs = ref.read(userPrefsProvider);
    _role = prefs.role;
    // The saved language if it is offered here; else the phone's own (a
    // Swahili reader's phone set to Bengali, visiting Bangladesh); else
    // English, rather than a saved Somali preference producing nothing useful
    // in Peru.
    _language = [
      prefs.language,
      deviceLanguage(),
    ].firstWhere(widget.languages.contains, orElse: () => 'en');
    _load();
  }

  Future<void> _load() async {
    final request = ++_request;
    setState(() {
      _loading = true;
      _failed = false;
    });
    Advice? advice;
    try {
      advice = await ref
          .read(hazardApiProvider)
          .advice(widget.risk.hazard, widget.place, role: _role, language: _language);
    } catch (_) {
      // Said on screen; the readings below are still there.
    }
    if (!mounted || request != _request) return;
    setState(() {
      _loading = false;
      _failed = advice == null;
      _advice = advice ?? _advice;
    });
  }

  void _setRole(String role) {
    _role = role;
    _load();
  }

  void _setLanguage(String language) {
    if (language == _language) return;
    _language = language;
    _load();
  }

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      const SectionTitle('What to do'),
      RoleDropdown(value: _role, label: 'Written for', onChanged: _setRole),
      if (widget.languages.length > 1) ...[const SizedBox(height: 10), _languageChips()],
      const SizedBox(height: 10),
      _content(),
    ],
  );

  Widget _languageChips() => Wrap(
    spacing: 8,
    runSpacing: 4,
    children: [
      for (final code in widget.languages)
        ChoiceChip(
          label: Text(languageOption(code).native),
          selected: _language == code,
          onSelected: (_) => _setLanguage(code),
        ),
    ],
  );

  Widget _content() {
    final advice = _advice;
    if (advice != null) {
      // Faded while advice for another choice is on its way.
      return Opacity(
        opacity: _loading ? 0.5 : 1,
        child: AdvicePanel(
          advice: advice,
          level: widget.risk.level,
          country: widget.place.countryCode,
        ),
      );
    }
    if (_failed) {
      return Row(
        children: [
          const Expanded(
            child: Text(
              'The advice could not be loaded. The readings below are still current.',
              style: TextStyle(color: AppColors.riskHigh),
            ),
          ),
          TextButton(onPressed: _load, child: const Text('Retry')),
        ],
      );
    }
    return const Padding(
      padding: EdgeInsets.all(24),
      child: Center(child: CircularProgressIndicator()),
    );
  }
}
