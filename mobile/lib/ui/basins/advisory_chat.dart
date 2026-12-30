import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../models/chat_turn.dart';
import '../../providers/api_providers.dart';
import '../shared/bordered_card.dart';
import '../theme.dart';

/// Questions about a basin's advice, mirroring the web dashboard: folded away
/// until asked for, and limited to a few questions. Needs a connection.
///
/// Give this a [ValueKey] of the role and language, so the conversation starts
/// over whenever the advice it is about changes.
class AdvisoryChat extends ConsumerStatefulWidget {
  const AdvisoryChat({
    super.key,
    required this.basinId,
    required this.role,
    required this.language,
  });

  final String basinId;
  final String role;
  final String language;

  @override
  ConsumerState<AdvisoryChat> createState() => _AdvisoryChatState();
}

class _AdvisoryChatState extends ConsumerState<AdvisoryChat> {
  /// The server's limit for one conversation.
  static const _questionLimit = 5;

  final _question = TextEditingController();
  List<ChatTurn> _turns = const [];
  int _remaining = _questionLimit;
  bool _isOpen = false;
  bool _sending = false;

  bool get _canAsk => !_sending && _remaining > 0;

  @override
  void dispose() {
    _question.dispose();
    super.dispose();
  }

  Future<void> _send() async {
    final question = _question.text.trim();
    if (question.isEmpty || !_canAsk) return;
    final earlier = _turns;
    setState(() {
      _turns = [...earlier, ChatTurn.fromUser(question)];
      _sending = true;
    });
    _question.clear();

    ChatTurn reply;
    var remaining = _remaining;
    try {
      final answer = await ref
          .read(basinApiProvider)
          .ask(
            widget.basinId,
            question,
            role: widget.role,
            language: widget.language,
            earlier: earlier,
          );
      reply = answer.reply;
      remaining = answer.remaining ?? remaining - 1;
    } catch (_) {
      reply = const ChatTurn.fromTayari(
        "Sorry, I couldn't respond just now. Check your connection and try again.",
      );
    }
    if (!mounted) return;
    setState(() {
      _turns = [..._turns, reply];
      _remaining = remaining;
      _sending = false;
    });
  }

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      TextButton.icon(
        onPressed: () => setState(() => _isOpen = !_isOpen),
        icon: Icon(_isOpen ? Icons.close : Icons.chat_bubble_outline, size: 16),
        label: Text(_isOpen ? 'Hide chat' : 'Ask about this advisory'),
        style: TextButton.styleFrom(
          foregroundColor: AppColors.accent,
          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
        ),
      ),
      if (_isOpen) ...[const SizedBox(height: 4), _conversation()],
    ],
  );

  Widget _conversation() => BorderedCard(
    color: AppColors.surfaceSunken,
    padding: const EdgeInsets.all(12),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (_turns.isEmpty) const _Suggestion(),
        for (final turn in _turns) _Bubble(turn),
        if (_sending) const _Thinking(),
        const SizedBox(height: 8),
        _questionField(),
        const SizedBox(height: 6),
        Text(
          '$_remaining of $_questionLimit questions remaining',
          style: const TextStyle(color: AppColors.textMuted, fontSize: 11),
        ),
      ],
    ),
  );

  Widget _questionField() => Row(
    crossAxisAlignment: CrossAxisAlignment.end,
    children: [
      Expanded(
        child: TextField(
          controller: _question,
          enabled: _canAsk,
          minLines: 1,
          maxLines: 3,
          textInputAction: TextInputAction.send,
          onSubmitted: (_) => _send(),
          decoration: InputDecoration(
            isDense: true,
            hintText: _remaining > 0 ? 'Ask a question…' : 'Question limit reached',
            contentPadding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
          ),
        ),
      ),
      const SizedBox(width: 8),
      SizedBox(
        height: 42,
        child: ElevatedButton(
          onPressed: _canAsk ? _send : null,
          style: ElevatedButton.styleFrom(padding: const EdgeInsets.symmetric(horizontal: 16)),
          child: const Text('Send'),
        ),
      ),
    ],
  );
}

class _Suggestion extends StatelessWidget {
  const _Suggestion();

  @override
  Widget build(BuildContext context) => const Padding(
    padding: EdgeInsets.symmetric(vertical: 8),
    child: Text(
      'Ask a question about this advisory — for example, '
      '"What should I do with my livestock?"',
      style: TextStyle(color: AppColors.textMuted, fontSize: 13, height: 1.4),
    ),
  );
}

class _Bubble extends StatelessWidget {
  const _Bubble(this.turn);

  final ChatTurn turn;

  @override
  Widget build(BuildContext context) => Align(
    alignment: turn.isUser ? Alignment.centerRight : Alignment.centerLeft,
    child: Container(
      margin: const EdgeInsets.symmetric(vertical: 4),
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 9),
      constraints: BoxConstraints(maxWidth: MediaQuery.sizeOf(context).width * 0.72),
      decoration: BoxDecoration(
        color: turn.isUser ? AppColors.accent : AppColors.surface,
        borderRadius: BorderRadius.circular(12),
        border: turn.isUser ? null : Border.all(color: AppColors.border),
      ),
      child: Text(
        turn.content,
        style: TextStyle(
          color: turn.isUser ? Colors.white : AppColors.textPrimary,
          fontSize: 14,
          height: 1.4,
        ),
      ),
    ),
  );
}

class _Thinking extends StatelessWidget {
  const _Thinking();

  @override
  Widget build(BuildContext context) => const Padding(
    padding: EdgeInsets.symmetric(vertical: 6, horizontal: 4),
    child: Text(
      'Thinking…',
      style: TextStyle(color: AppColors.textMuted, fontSize: 13, fontStyle: FontStyle.italic),
    ),
  );
}
