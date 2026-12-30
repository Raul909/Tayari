import 'dart:io' show Platform;
import 'dart:math' show min;

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../app_info.dart';
import '../../models/user_feedback.dart';
import '../../providers/api_providers.dart';
import '../../providers/auth_provider.dart';
import '../../services/api/api_error.dart';
import '../shared/labelled.dart';
import '../shared/spinner.dart';
import '../theme.dart';
import 'rating_scale.dart';

/// Opens the feedback sheet. Mirrors the website's feedback dialog: two modes,
/// "Share feedback" (a 1–5 rating and an optional comment) and "Report a
/// problem" (what went wrong, with the app version and device attached so the
/// bug can be reproduced). Guests can leave an email for a reply.
Future<void> showFeedbackSheet(BuildContext context) => showModalBottomSheet<void>(
  context: context,
  isScrollControlled: true,
  backgroundColor: AppColors.surface,
  shape: const RoundedRectangleBorder(
    borderRadius: BorderRadius.vertical(top: Radius.circular(12)),
  ),
  builder: (_) => const _FeedbackSheet(),
);

class _FeedbackSheet extends ConsumerStatefulWidget {
  const _FeedbackSheet();

  @override
  ConsumerState<_FeedbackSheet> createState() => _FeedbackSheetState();
}

class _FeedbackSheetState extends ConsumerState<_FeedbackSheet> {
  final _comment = TextEditingController();
  final _contact = TextEditingController();
  FeedbackKind _kind = FeedbackKind.feedback;
  int? _rating;
  bool _sending = false;
  bool _sent = false;
  String? _error;

  bool get _isBug => _kind == FeedbackKind.bug;

  @override
  void dispose() {
    _comment.dispose();
    _contact.dispose();
    super.dispose();
  }

  /// What is missing before it can be sent, or null.
  String? _mistake() {
    if (!_isBug && _rating == null) return 'Choose a rating from 1 to 5.';
    if (_isBug && _comment.text.trim().length < 5) return 'Say what went wrong in a few words.';
    return null;
  }

  Future<void> _submit() async {
    final mistake = _mistake();
    setState(() {
      _error = mistake;
      _sending = mistake == null;
    });
    if (mistake != null) return;

    final user = ref.read(authUserProvider).valueOrNull;
    try {
      await ref
          .read(feedbackApiProvider)
          .send(
            UserFeedback(
              kind: _kind,
              rating: _isBug ? null : _rating,
              comment: _comment.text.trim(),
              contact: user?.email ?? _contact.text.trim(),
              context: _isBug
                  ? {..._phoneDetails(context), 'time': DateTime.now().toUtc().toIso8601String()}
                  : const {},
            ),
          );
      if (!mounted) return;
      setState(() => _sent = true);
      // Long enough to read the thanks.
      await Future<void>.delayed(const Duration(milliseconds: 2200));
      if (mounted) Navigator.of(context).pop();
    } on ApiException catch (problem) {
      if (!mounted) return;
      setState(() {
        _error = problem.message;
        _sending = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) => Padding(
    // Stay above the keyboard.
    padding: EdgeInsets.only(bottom: MediaQuery.viewInsetsOf(context).bottom),
    child: SafeArea(
      top: false,
      child: SingleChildScrollView(
        padding: const EdgeInsets.fromLTRB(20, 12, 20, 20),
        child: _sent ? _thanks() : _form(),
      ),
    ),
  );

  Widget _thanks() {
    final isSignedIn = ref.read(authUserProvider).valueOrNull != null;
    return _Thanks(kind: _kind, canReply: isSignedIn || _contact.text.trim().isNotEmpty);
  }

  Widget _form() {
    final user = ref.watch(authUserProvider).valueOrNull;
    final error = _error;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      mainAxisSize: MainAxisSize.min,
      children: [
        const _SheetHeader(),
        const SizedBox(height: 8),
        _kindSwitch(),
        const SizedBox(height: 18),
        if (!_isBug) ...[
          Labelled(
            'How useful is Tayari for you?',
            child: RatingScale(
              value: _rating,
              onChanged: (rating) => setState(() => _rating = rating),
            ),
          ),
          const SizedBox(height: 18),
        ],
        Labelled(
          _isBug ? 'What went wrong?' : 'Anything to add? (optional)',
          child: TextField(
            controller: _comment,
            minLines: 3,
            maxLines: 6,
            maxLength: 4000,
            textCapitalization: TextCapitalization.sentences,
            decoration: InputDecoration(
              counterText: '',
              hintText: _isBug
                  ? 'What did you do, what happened, and what did you expect?'
                  : 'What works, what does not, or what is missing?',
            ),
          ),
        ),
        if (user == null) ...[
          const SizedBox(height: 14),
          Labelled(
            'Email for a reply (optional)',
            child: TextField(
              controller: _contact,
              keyboardType: TextInputType.emailAddress,
              autofillHints: const [AutofillHints.email],
            ),
          ),
        ],
        if (_isBug) ...[const SizedBox(height: 14), _SentDetails(_phoneDetails(context))],
        if (error != null) ...[
          const SizedBox(height: 10),
          Text(error, style: const TextStyle(color: AppColors.riskExtreme, fontSize: 13)),
        ],
        const SizedBox(height: 18),
        FilledButton(
          onPressed: _sending ? null : _submit,
          child: _sending
              ? const Spinner.onButton()
              : Text(_isBug ? 'Send report' : 'Send feedback'),
        ),
        const SizedBox(height: 12),
        Text(
          '${user == null ? '' : 'Signed in as ${user.email}. '}Powered by LaunchPixel.',
          textAlign: TextAlign.center,
          style: const TextStyle(color: AppColors.textMuted, fontSize: 12),
        ),
      ],
    );
  }

  Widget _kindSwitch() => SegmentedButton<FeedbackKind>(
    segments: const [
      ButtonSegment(value: FeedbackKind.feedback, label: Text('Share feedback')),
      ButtonSegment(value: FeedbackKind.bug, label: Text('Report a problem')),
    ],
    selected: {_kind},
    showSelectedIcon: false,
    onSelectionChanged: (choice) => setState(() {
      _kind = choice.first;
      _error = null;
    }),
  );
}

/// What is needed to see the same problem again.
Map<String, String> _phoneDetails(BuildContext context) {
  final screen = MediaQuery.sizeOf(context);
  final device = '${Platform.operatingSystem} ${Platform.operatingSystemVersion}';
  return {
    'app': 'android $kAppVersion',
    'device': device.substring(0, min(120, device.length)),
    'screen': '${screen.width.round()}x${screen.height.round()}',
  };
}

class _SheetHeader extends StatelessWidget {
  const _SheetHeader();

  @override
  Widget build(BuildContext context) => Column(
    children: [
      Container(
        width: 40,
        height: 4,
        margin: const EdgeInsets.only(bottom: 12),
        decoration: BoxDecoration(
          color: AppColors.borderStrong,
          borderRadius: BorderRadius.circular(2),
        ),
      ),
      Row(
        children: [
          const Expanded(
            child: Text(
              'Send feedback',
              style: TextStyle(fontSize: 20, fontWeight: FontWeight.w700),
            ),
          ),
          IconButton(
            icon: const Icon(Icons.close, size: 22),
            color: AppColors.textMuted,
            tooltip: 'Close',
            onPressed: () => Navigator.of(context).pop(),
          ),
        ],
      ),
    ],
  );
}

/// Shows, folded away, what goes with a problem report besides the words.
class _SentDetails extends StatelessWidget {
  const _SentDetails(this.details);

  final Map<String, String> details;

  @override
  Widget build(BuildContext context) => Theme(
    data: Theme.of(context).copyWith(dividerColor: Colors.transparent),
    child: ExpansionTile(
      tilePadding: EdgeInsets.zero,
      expandedAlignment: Alignment.centerLeft,
      expandedCrossAxisAlignment: CrossAxisAlignment.start,
      title: const Text(
        'Sent with your report, to help us reproduce it',
        style: TextStyle(fontSize: 13, color: AppColors.textSecondary),
      ),
      children: [
        for (final detail in details.entries)
          Text(
            '${detail.key}: ${detail.value}',
            style: const TextStyle(fontSize: 12.5, color: AppColors.textSecondary),
          ),
      ],
    ),
  );
}

class _Thanks extends StatelessWidget {
  const _Thanks({required this.kind, required this.canReply});

  final FeedbackKind kind;

  /// They left an address, so a reply is possible.
  final bool canReply;

  @override
  Widget build(BuildContext context) {
    final received = switch (kind) {
      FeedbackKind.bug => 'Your report reached the Tayari team. It helps us fix things faster.',
      FeedbackKind.feedback => 'Your feedback reached the Tayari team.',
    };
    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        const SizedBox(height: 12),
        const Icon(Icons.check_circle_outline, color: AppColors.riskLow, size: 40),
        const SizedBox(height: 12),
        const Text('Thank you', style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700)),
        const SizedBox(height: 6),
        Text(
          canReply ? '$received We may reply by email.' : received,
          textAlign: TextAlign.center,
          style: const TextStyle(color: AppColors.textSecondary, height: 1.45),
        ),
        const SizedBox(height: 20),
      ],
    );
  }
}
