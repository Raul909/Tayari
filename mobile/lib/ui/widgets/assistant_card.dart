import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../providers/auth_provider.dart';
import '../../providers/prefs_provider.dart';
import '../../services/account_api.dart';
import '../../services/hazard_api.dart';
import '../theme.dart';
import 'auth_sheet.dart';

const _kGuest = 'tayari.assistant';

class _Turn {
  const _Turn(this.role, this.content, this.context);
  final String role; // 'user' | 'assistant'
  final String content;
  final String context;

  Map<String, String> toJson() => {'role': role, 'content': content, 'context': context};
}

String _contextOf(Place p) => 'loc:${p.latitude.toStringAsFixed(2)},${p.longitude.toStringAsFixed(2)}';

/// "Ask about this place", answered from the place's live assessment
/// (POST /api/assistant). Signed in, the server remembers the conversation and
/// the person's situation; as a guest it is kept on this phone and moved into
/// the account at sign-in. Works without an account either way.
class AssistantCard extends ConsumerStatefulWidget {
  const AssistantCard({super.key, required this.place});
  final Place place;

  @override
  ConsumerState<AssistantCard> createState() => _AssistantCardState();
}

class _AssistantCardState extends ConsumerState<AssistantCard> {
  final _controller = TextEditingController();
  List<_Turn> _turns = [];
  bool _busy = false;
  String? _error;
  String? _loadedFor;

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  List<_Turn> _readGuest() {
    try {
      final raw = ref.read(sharedPrefsProvider).getString(_kGuest);
      return [
        for (final t in (jsonDecode(raw ?? '[]') as List))
          _Turn(t['role'] as String, t['content'] as String, (t['context'] ?? '') as String),
      ];
    } catch (_) {
      return [];
    }
  }

  Future<void> _writeGuest(List<_Turn> turns) => ref.read(sharedPrefsProvider).setString(
        _kGuest,
        jsonEncode([for (final t in turns.skip(turns.length > 20 ? turns.length - 20 : 0)) t.toJson()]),
      );

  Future<void> _load(String? userId) async {
    final here = _contextOf(widget.place);
    final key = '$userId|$here';
    if (_loadedFor == key) return;
    _loadedFor = key;
    if (userId == null) {
      setState(() => _turns = _readGuest().where((t) => t.context == here).toList());
      return;
    }
    final api = AccountApi();
    try {
      final guest = _readGuest();
      if (guest.isNotEmpty) {
        await api.importMemory([for (final t in guest) {'role': t.role, 'content': t.content}], widget.place);
        await ref.read(sharedPrefsProvider).remove(_kGuest);
      }
      final memory = await api.memory();
      if (!mounted) return;
      setState(() => _turns = [
            for (final m in memory)
              if (m['context'] == here)
                _Turn(m['role'] as String, m['content'] as String, here),
          ]);
    } catch (_) {
      // Offline: start empty; the history is still on the server.
    }
  }

  Future<void> _ask() async {
    final message = _controller.text.trim();
    if (message.isEmpty || _busy) return;
    final signedIn = ref.read(authUserProvider).valueOrNull != null;
    final here = _contextOf(widget.place);
    final recent = [
      for (final t in _turns.skip(_turns.length > 8 ? _turns.length - 8 : 0))
        {'role': t.role, 'content': t.content},
    ];
    setState(() {
      _busy = true;
      _error = null;
      _turns = [..._turns, _Turn('user', message, here)];
    });
    _controller.clear();
    try {
      final data = await AccountApi().ask(
        place: widget.place,
        message: message,
        sessionMessages: signedIn ? const [] : recent,
      );
      if (!mounted) return;
      final next = [..._turns, _Turn('assistant', data['reply'] as String? ?? '', here)];
      setState(() => _turns = next);
      if (!signedIn) {
        await _writeGuest([..._readGuest().where((t) => t.context != here), ...next]);
      }
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _turns = _turns.sublist(0, _turns.length - 1);
        _controller.text = message;
        _error = AccountApi.describe(e, fallback: 'Could not get an answer. Try again.');
      });
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _clear() async {
    final signedIn = ref.read(authUserProvider).valueOrNull != null;
    if (signedIn) {
      await AccountApi().clearMemory().catchError((_) {});
    } else {
      final here = _contextOf(widget.place);
      await _writeGuest(_readGuest().where((t) => t.context != here).toList());
    }
    if (mounted) setState(() => _turns = []);
  }

  @override
  Widget build(BuildContext context) {
    final user = ref.watch(authUserProvider).valueOrNull;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) _load(user?.id);
    });
    final name = widget.place.name ?? 'this place';

    return Padding(
      padding: const EdgeInsets.only(top: 20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              Expanded(
                child: Text('Ask about $name',
                    style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700)),
              ),
              if (_turns.isNotEmpty) TextButton(onPressed: _clear, child: const Text('Clear')),
            ],
          ),
          for (final t in _turns)
            Padding(
              padding: const EdgeInsets.only(top: 10),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(t.role == 'user' ? 'You' : 'Tayari',
                      style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: AppColors.textMuted)),
                  const SizedBox(height: 2),
                  Text(t.content,
                      style: TextStyle(
                          height: 1.45,
                          color: t.role == 'user' ? AppColors.textSecondary : AppColors.textPrimary)),
                ],
              ),
            ),
          if (_busy)
            const Padding(
              padding: EdgeInsets.only(top: 10),
              child: Text('Checking the latest data…', style: TextStyle(color: AppColors.textMuted)),
            ),
          const SizedBox(height: 10),
          Row(
            crossAxisAlignment: CrossAxisAlignment.end,
            children: [
              Expanded(
                child: TextField(
                  controller: _controller,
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
          ),
          if (_error != null)
            Padding(
              padding: const EdgeInsets.only(top: 6),
              child: Text(_error!, style: const TextStyle(color: AppColors.riskExtreme, fontSize: 13)),
            ),
          const SizedBox(height: 6),
          user != null
              ? const Text(
                  'Tayari remembers what you tell it here, so later answers can account for your situation.',
                  style: TextStyle(fontSize: 12, color: AppColors.textMuted))
              : Wrap(
                  crossAxisAlignment: WrapCrossAlignment.center,
                  children: [
                    const Text('Answers use the live data above. ',
                        style: TextStyle(fontSize: 12, color: AppColors.textMuted)),
                    GestureDetector(
                      onTap: () => showAuthSheet(context),
                      child: const Text('Sign in',
                          style: TextStyle(
                              fontSize: 12, color: AppColors.accent, decoration: TextDecoration.underline)),
                    ),
                    const Text(' to have it remember your situation.',
                        style: TextStyle(fontSize: 12, color: AppColors.textMuted)),
                  ],
                ),
        ],
      ),
    );
  }
}
