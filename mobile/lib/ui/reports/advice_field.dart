import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../models/posted_report.dart';
import '../../providers/api_providers.dart';
import '../../providers/prefs_provider.dart';
import '../shared/actions.dart';
import '../shared/spinner.dart';
import '../theme.dart';

/// "Give advice" on a report: a button that turns into a text field.
class AdviceField extends ConsumerStatefulWidget {
  const AdviceField({super.key, required this.report, required this.onSent});

  final PostedReport report;

  /// The advice was accepted; the report now includes it.
  final ValueChanged<PostedReport> onSent;

  @override
  ConsumerState<AdviceField> createState() => _AdviceFieldState();
}

class _AdviceFieldState extends ConsumerState<AdviceField> {
  final _advice = TextEditingController();
  bool _isOpen = false;
  bool _sending = false;

  @override
  void dispose() {
    _advice.dispose();
    super.dispose();
  }

  Future<void> _send() async {
    final message = _advice.text.trim();
    if (message.length < 2) return;

    setState(() => _sending = true);
    try {
      final role = ref.read(userPrefsProvider).role;
      final updated = await ref
          .read(reportApiProvider)
          .giveAdvice(widget.report.id, message, role: role);
      if (!mounted) return;
      _advice.clear();
      _isOpen = false;
      widget.onSent(updated);
    } catch (_) {
      if (mounted) showMessage(context, 'Could not send advice. Try again when online.');
    } finally {
      if (mounted) setState(() => _sending = false);
    }
  }

  @override
  Widget build(BuildContext context) => _isOpen ? _field() : _button();

  Widget _button() {
    final count = widget.report.advice.length;
    return TextButton.icon(
      onPressed: () => setState(() => _isOpen = true),
      icon: const Icon(Icons.forum_outlined, size: 16),
      label: Text(count == 0 ? 'Give advice' : 'Give advice ($count)'),
    );
  }

  Widget _field() => Row(
    children: [
      Expanded(
        child: TextField(
          controller: _advice,
          decoration: const InputDecoration(
            hintText: 'Share advice or a safe route…',
            isDense: true,
          ),
          minLines: 1,
          maxLines: 3,
        ),
      ),
      const SizedBox(width: 8),
      IconButton(
        icon: _sending ? const Spinner() : const Icon(Icons.send, color: AppColors.accent),
        tooltip: 'Send',
        onPressed: _sending ? null : _send,
      ),
    ],
  );
}
