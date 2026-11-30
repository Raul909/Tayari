import 'dart:io' show Platform;

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../app_info.dart';
import '../../providers/auth_provider.dart';
import '../../providers/db_provider.dart';
import '../../services/auth_service.dart';
import '../theme.dart';

/// Opens the feedback sheet. Mirrors the website's feedback dialog: two modes,
/// "Share feedback" (a 1–5 rating and an optional comment) and "Report a
/// problem" (what went wrong, with the app version and device attached so the
/// bug can be reproduced). Guests can leave an email for a reply.
Future<void> showFeedbackSheet(BuildContext context) {
  return showModalBottomSheet<void>(
    context: context,
    isScrollControlled: true,
    backgroundColor: AppColors.surface,
    shape: const RoundedRectangleBorder(
      borderRadius: BorderRadius.vertical(top: Radius.circular(12)),
    ),
    builder: (_) => const _FeedbackSheet(),
  );
}

/// A plain 1–5 scale: numbers mean the same thing on every phone and in every
/// culture, and the words under the ends say what the scale runs from and to.
const _ratingLabels = {
  1: 'Very poor',
  2: 'Poor',
  3: 'Okay',
  4: 'Good',
  5: 'Very good',
};

class _FeedbackSheet extends ConsumerStatefulWidget {
  const _FeedbackSheet();

  @override
  ConsumerState<_FeedbackSheet> createState() => _FeedbackSheetState();
}

class _FeedbackSheetState extends ConsumerState<_FeedbackSheet> {
  String _kind = 'feedback';
  int? _rating;
  final _commentController = TextEditingController();
  final _contactController = TextEditingController();
  bool _submitting = false;
  bool _submitted = false;
  String? _error;

  @override
  void dispose() {
    _commentController.dispose();
    _contactController.dispose();
    super.dispose();
  }

  Map<String, String> _context(BuildContext context) {
    final size = MediaQuery.of(context).size;
    final device = '${Platform.operatingSystem} ${Platform.operatingSystemVersion}';
    return {
      'app': 'android $kAppVersion',
      'device': device.length > 120 ? device.substring(0, 120) : device,
      'screen': '${size.width.round()}x${size.height.round()}',
      'time': DateTime.now().toUtc().toIso8601String(),
    };
  }

  Future<void> _submit() async {
    final comment = _commentController.text.trim();
    if (_kind == 'feedback' && _rating == null) {
      setState(() => _error = 'Choose a rating from 1 to 5.');
      return;
    }
    if (_kind == 'bug' && comment.length < 5) {
      setState(() => _error = 'Say what went wrong in a few words.');
      return;
    }
    setState(() {
      _error = null;
      _submitting = true;
    });

    final user = ref.read(authUserProvider).valueOrNull;
    try {
      await ref.read(apiClientProvider).submitFeedback(
            kind: _kind,
            rating: _kind == 'feedback' ? _rating : null,
            comment: comment,
            contact: user?.email ?? _contactController.text.trim(),
            context: _kind == 'bug' ? _context(context) : null,
            token: AuthService().token,
          );
      if (!mounted) return;
      setState(() => _submitted = true);
      await Future.delayed(const Duration(milliseconds: 2200));
      if (mounted) Navigator.of(context).pop();
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _error = e.toString().replaceFirst('Exception: ', '');
        _submitting = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final bottomInset = MediaQuery.of(context).viewInsets.bottom;
    return Padding(
      padding: EdgeInsets.only(bottom: bottomInset),
      child: SafeArea(
        top: false,
        child: SingleChildScrollView(
          padding: const EdgeInsets.fromLTRB(20, 12, 20, 20),
          child: _submitted ? _buildSuccess() : _buildForm(context),
        ),
      ),
    );
  }

  Widget _buildSuccess() {
    final user = ref.read(authUserProvider).valueOrNull;
    final replyable = user != null || _contactController.text.trim().isNotEmpty;
    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        const SizedBox(height: 12),
        const Icon(Icons.check_circle_outline, color: AppColors.riskLow, size: 40),
        const SizedBox(height: 12),
        const Text('Thank you', style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700)),
        const SizedBox(height: 6),
        Text(
          (_kind == 'bug'
                  ? 'Your report reached the Tayari team. It helps us fix things faster.'
                  : 'Your feedback reached the Tayari team.') +
              (replyable ? ' We may reply by email.' : ''),
          textAlign: TextAlign.center,
          style: const TextStyle(color: AppColors.textSecondary, height: 1.45),
        ),
        const SizedBox(height: 20),
      ],
    );
  }

  Widget _buildForm(BuildContext context) {
    final user = ref.watch(authUserProvider).valueOrNull;
    final details = _context(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      mainAxisSize: MainAxisSize.min,
      children: [
        Center(
          child: Container(
            width: 40,
            height: 4,
            margin: const EdgeInsets.only(bottom: 12),
            decoration: BoxDecoration(color: AppColors.borderStrong, borderRadius: BorderRadius.circular(2)),
          ),
        ),
        Row(
          children: [
            const Expanded(
              child: Text('Send feedback', style: TextStyle(fontSize: 20, fontWeight: FontWeight.w700)),
            ),
            IconButton(
              icon: const Icon(Icons.close, size: 22),
              color: AppColors.textMuted,
              tooltip: 'Close',
              onPressed: () => Navigator.of(context).pop(),
            ),
          ],
        ),
        const SizedBox(height: 8),
        SegmentedButton<String>(
          segments: const [
            ButtonSegment(value: 'feedback', label: Text('Share feedback')),
            ButtonSegment(value: 'bug', label: Text('Report a problem')),
          ],
          selected: {_kind},
          showSelectedIcon: false,
          onSelectionChanged: (s) => setState(() {
            _kind = s.first;
            _error = null;
          }),
        ),
        const SizedBox(height: 18),
        if (_kind == 'feedback') ...[
          _label('How useful is Tayari for you?'),
          const SizedBox(height: 8),
          Row(
            children: [
              for (final value in _ratingLabels.keys) ...[
                if (value > 1) const SizedBox(width: 6),
                Expanded(child: _ratingButton(value)),
              ],
            ],
          ),
          const SizedBox(height: 6),
          ExcludeSemantics(
            child: Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Text(_ratingLabels[1]!, style: const TextStyle(fontSize: 12, color: AppColors.textMuted)),
                Text(_ratingLabels[5]!, style: const TextStyle(fontSize: 12, color: AppColors.textMuted)),
              ],
            ),
          ),
          const SizedBox(height: 18),
        ],
        _label(_kind == 'bug' ? 'What went wrong?' : 'Anything to add? (optional)'),
        const SizedBox(height: 8),
        TextField(
          controller: _commentController,
          minLines: 3,
          maxLines: 6,
          maxLength: 4000,
          textCapitalization: TextCapitalization.sentences,
          decoration: InputDecoration(
            counterText: '',
            hintText: _kind == 'bug'
                ? 'What did you do, what happened, and what did you expect?'
                : 'What works, what does not, or what is missing?',
          ),
        ),
        if (user == null) ...[
          const SizedBox(height: 14),
          _label('Email for a reply (optional)'),
          const SizedBox(height: 8),
          TextField(
            controller: _contactController,
            keyboardType: TextInputType.emailAddress,
            autofillHints: const [AutofillHints.email],
          ),
        ],
        if (_kind == 'bug') ...[
          const SizedBox(height: 14),
          Theme(
            data: Theme.of(context).copyWith(dividerColor: Colors.transparent),
            child: ExpansionTile(
              tilePadding: EdgeInsets.zero,
              title: const Text('Sent with your report, to help us reproduce it',
                  style: TextStyle(fontSize: 13, color: AppColors.textSecondary)),
              children: [
                for (final e in details.entries.where((e) => e.key != 'time'))
                  Align(
                    alignment: Alignment.centerLeft,
                    child: Text('${e.key}: ${e.value}',
                        style: const TextStyle(fontSize: 12.5, color: AppColors.textSecondary)),
                  ),
              ],
            ),
          ),
        ],
        if (_error != null) ...[
          const SizedBox(height: 10),
          Text(_error!, style: const TextStyle(color: AppColors.riskExtreme, fontSize: 13)),
        ],
        const SizedBox(height: 18),
        FilledButton(
          onPressed: _submitting ? null : _submit,
          child: _submitting
              ? const SizedBox(
                  width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
              : Text(_kind == 'bug' ? 'Send report' : 'Send feedback'),
        ),
        const SizedBox(height: 12),
        Center(
          child: Text(
            '${user != null ? 'Signed in as ${user.email}. ' : ''}Powered by LaunchPixel.',
            style: const TextStyle(color: AppColors.textMuted, fontSize: 12),
          ),
        ),
      ],
    );
  }

  Widget _label(String text) =>
      Text(text, style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: AppColors.textPrimary));

  Widget _ratingButton(int value) {
    final selected = _rating == value;
    return Semantics(
      button: true,
      selected: selected,
      label: '$value, ${_ratingLabels[value]}',
      excludeSemantics: true,
      child: InkWell(
        onTap: () => setState(() => _rating = value),
        borderRadius: BorderRadius.circular(4),
        child: Container(
          height: 48,
          alignment: Alignment.center,
          decoration: BoxDecoration(
            color: selected ? AppColors.accent : AppColors.surface,
            borderRadius: BorderRadius.circular(4),
            border: Border.all(color: selected ? AppColors.accent : AppColors.borderStrong),
          ),
          child: Text(
            '$value',
            style: TextStyle(
              fontSize: 16,
              fontWeight: FontWeight.w600,
              color: selected ? Colors.white : AppColors.textPrimary,
            ),
          ),
        ),
      ),
    );
  }
}
