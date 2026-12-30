import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../models/advice.dart';
import '../../providers/api_providers.dart';
import '../../services/speech/advice_reader.dart';
import '../../services/speech/speaker.dart';

/// Reads advice aloud. For people who cannot read, or cannot read this language
/// well, hearing it is the difference between a warning and a wall of text.
/// How it is read, and when there is no button: see [AdviceReader].
class ListenButton extends ConsumerStatefulWidget {
  const ListenButton({
    super.key,
    required this.parts,
    required this.language,
    this.country,
    this.speech,
  });

  /// The title, the body and each step.
  final List<String> parts;
  final String language;
  final String? country;

  /// The advice as clips, when Tayari has a voice for it.
  final Speech? speech;

  @override
  ConsumerState<ListenButton> createState() => _ListenButtonState();
}

class _ListenButtonState extends ConsumerState<ListenButton> {
  late AdviceReader _reader = _newReader();

  AdviceReader _newReader() => AdviceReader(
    speaker: Speaker(),
    fetchClip: ref.read(hazardApiProvider).clip,
    parts: widget.parts,
    language: widget.language,
    country: widget.country,
    speech: widget.speech,
  )..findVoice();

  @override
  void didUpdateWidget(ListenButton old) {
    super.didUpdateWidget(old);
    if (old.language != widget.language ||
        old.country != widget.country ||
        old.parts.join('\n') != widget.parts.join('\n')) {
      _reader.dispose();
      _reader = _newReader();
    }
  }

  @override
  void dispose() {
    _reader.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => ListenableBuilder(
    listenable: _reader,
    builder: (context, _) {
      if (!_reader.canRead) return const SizedBox.shrink();
      final idle = _reader.state == Reading.idle;
      return OutlinedButton.icon(
        onPressed: idle ? _reader.read : _reader.stop,
        icon: Icon(idle ? Icons.volume_up : Icons.stop, size: 18),
        label: Text(switch (_reader.state) {
          Reading.idle => 'Listen',
          Reading.loading => 'Loading',
          Reading.playing => 'Stop',
        }),
      );
    },
  );
}
