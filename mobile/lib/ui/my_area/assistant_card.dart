import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../models/chat_turn.dart';
import '../../models/place.dart';
import '../../providers/api_providers.dart';
import '../../providers/assistant_provider.dart';
import '../../providers/auth_provider.dart';
import '../../services/api/api_error.dart';
import '../account/auth_dialog.dart';
import '../theme.dart';

/// "Ask about this place", answered from the place's live assessment.
///
/// Signed in, the server remembers the conversation and the person's
/// situation; a guest's stays on this phone and moves into the account at
/// sign-in. Works without an account either way.
class AssistantCard extends ConsumerStatefulWidget {
  const AssistantCard({super.key, required this.place});

  final Place place;

  @override
  ConsumerState<AssistantCard> createState() => _AssistantCardState();
}

class _AssistantCardState extends ConsumerState<AssistantCard> {
  /// How much of the conversation is sent along for a guest.
  static const _recentTurns = 8;

  final _question = TextEditingController();
  List<ChatTurn> _turns = const [];
  bool _busy = false;
  String? _error;

  bool get _isSignedIn => ref.read(authUserProvider).valueOrNull != null;

  @override
  void initState() {
    super.initState();
    // Now, and again when someone signs in or out.
    ref.listenManual(
      authUserProvider.select((user) => user.valueOrNull?.id),
      (_, userId) => _load(isSignedIn: userId != null),
      fireImmediately: true,
    );
  }

  @override
  void dispose() {
    _question.dispose();
    super.dispose();
  }

  Future<void> _load({required bool isSignedIn}) async {
    final history = ref.read(assistantHistoryProvider);
    try {
      final turns = isSignedIn
          ? await history.inAccount(widget.place)
          : history.onPhone(widget.place);
      if (mounted) setState(() => _turns = turns);
    } catch (_) {
      // Offline: start empty; the history is still on the server.
    }
  }

  Future<void> _ask() async {
    final question = _question.text.trim();
    if (question.isEmpty || _busy) return;
    final isSignedIn = _isSignedIn;
    final earlier = _turns;
    setState(() {
      _busy = true;
      _error = null;
      _turns = [...earlier, ChatTurn.fromUser(question)];
    });
    _question.clear();
    try {
      final reply = await ref
          .read(assistantApiProvider)
          .ask(question, widget.place, recent: isSignedIn ? const [] : _lastOf(earlier));
      if (!mounted) return;
      setState(() => _turns = [..._turns, reply]);
      if (!isSignedIn) {
        await ref.read(assistantHistoryProvider).keepOnPhone(widget.place, _turns);
      }
    } catch (error) {
      if (!mounted) return;
      // Put the question back, ready to send again.
      _question.text = question;
      setState(() {
        _turns = earlier;
        _error = describeError(error, fallback: 'Could not get an answer. Try again.');
      });
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  static List<ChatTurn> _lastOf(List<ChatTurn> turns) =>
      turns.length > _recentTurns ? turns.sublist(turns.length - _recentTurns) : turns;

  Future<void> _clear() async {
    final history = ref.read(assistantHistoryProvider);
    if (_isSignedIn) {
      await history.forgetInAccount().catchError((_) {});
    } else {
      await history.forgetOnPhone(widget.place);
    }
    if (mounted) setState(() => _turns = const []);
  }

  @override
  Widget build(BuildContext context) {
    final isSignedIn = ref.watch(authUserProvider).valueOrNull != null;
    final error = _error;
    return Padding(
      padding: const EdgeInsets.only(top: 20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(
                  'Ask about ${widget.place.name ?? 'this place'}',
                  style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
                ),
              ),
              if (_turns.isNotEmpty) TextButton(onPressed: _clear, child: const Text('Clear')),
            ],
          ),
          for (final turn in _turns) _Turn(turn),
          if (_busy)
            const Padding(
              padding: EdgeInsets.only(top: 10),
              child: Text(
                'Checking the latest data…',
                style: TextStyle(color: AppColors.textMuted),
              ),
            ),
          const SizedBox(height: 10),
          _questionField(),
          if (error != null) ...[
            const SizedBox(height: 6),
            Text(error, style: const TextStyle(color: AppColors.riskExtreme, fontSize: 13)),
          ],
          const SizedBox(height: 6),
          _MemoryNote(isSignedIn: isSignedIn),
        ],
      ),
    );
  }

  Widget _questionField() => Row(
    crossAxisAlignment: CrossAxisAlignment.end,
    children: [
      Expanded(
        child: TextField(
          controller: _question,
          minLines: 1,
          maxLines: 4,
          maxLength: 600,
          textCapitalization: TextCapitalization.sentences,
          decoration: InputDecoration(
            counterText: '',
            hintText: _turns.isEmpty
                ? 'For example: is it safe to travel there this week?'
                : 'Ask a follow-up',
          ),
          onSubmitted: (_) => _ask(),
        ),
      ),
      const SizedBox(width: 8),
      IconButton.filled(
        onPressed: _busy ? null : _ask,
        icon: const Icon(Icons.send),
        tooltip: 'Ask',
      ),
    ],
  );
}

class _Turn extends StatelessWidget {
  const _Turn(this.turn);

  final ChatTurn turn;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(top: 10),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          turn.isUser ? 'You' : 'Tayari',
          style: const TextStyle(
            fontSize: 12,
            fontWeight: FontWeight.w600,
            color: AppColors.textMuted,
          ),
        ),
        const SizedBox(height: 2),
        Text(
          turn.content,
          style: TextStyle(
            height: 1.45,
            color: turn.isUser ? AppColors.textSecondary : AppColors.textPrimary,
          ),
        ),
      ],
    ),
  );
}

/// What Tayari remembers of the conversation, which depends on an account.
class _MemoryNote extends StatelessWidget {
  const _MemoryNote({required this.isSignedIn});

  static const _style = TextStyle(fontSize: 12, color: AppColors.textMuted);

  final bool isSignedIn;

  @override
  Widget build(BuildContext context) {
    if (isSignedIn) {
      return const Text(
        'Tayari remembers what you tell it here, so later answers can account for your situation.',
        style: _style,
      );
    }
    return Wrap(
      crossAxisAlignment: WrapCrossAlignment.center,
      children: [
        const Text('Answers use the live data above. ', style: _style),
        GestureDetector(
          onTap: () => showAuthDialog(context),
          child: Text(
            'Sign in',
            style: _style.copyWith(color: AppColors.accent, decoration: TextDecoration.underline),
          ),
        ),
        const Text(' to have it remember your situation.', style: _style),
      ],
    );
  }
}
