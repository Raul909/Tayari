import 'package:flutter/material.dart';
import 'package:flutter_tts/flutter_tts.dart';

/// Reads text aloud with the phone's own text-to-speech engine.
///
/// For people who cannot read, or cannot read this language well, hearing the
/// advice is the difference between a warning and a wall of text. It costs
/// nothing and works offline. The button only appears when the phone has a
/// voice for the language: a Somali advisory read by an English voice would be
/// worse than none.
class ListenButton extends StatefulWidget {
  const ListenButton({super.key, required this.text, required this.language});
  final String text;
  final String language;

  @override
  State<ListenButton> createState() => _ListenButtonState();
}

/// Locales to try for each of Tayari's language codes, most common first.
const _locales = {
  'en': ['en-GB', 'en-US', 'en'],
  'so': ['so-SO', 'so'],
  'sw': ['sw-KE', 'sw-TZ', 'sw'],
  'ar': ['ar-SA', 'ar-EG', 'ar-SD', 'ar'],
  'hi': ['hi-IN', 'hi'],
  'bn': ['bn-BD', 'bn-IN', 'bn'],
  'ur': ['ur-PK', 'ur-IN', 'ur'],
  'ne': ['ne-NP', 'ne'],
  'ta': ['ta-IN', 'ta-LK', 'ta'],
  'zh': ['zh-CN', 'zh'],
  'ja': ['ja-JP', 'ja'],
  'id': ['id-ID', 'in-ID', 'id'],
  'fil': ['fil-PH', 'tl-PH', 'fil'],
  'vi': ['vi-VN', 'vi'],
  'th': ['th-TH', 'th'],
  'tr': ['tr-TR', 'tr'],
  'fa': ['fa-IR', 'fa'],
  'ps': ['ps-AF', 'ps'],
  'es': ['es-419', 'es-MX', 'es-ES', 'es'],
  'pt': ['pt-BR', 'pt-PT', 'pt'],
  'fr': ['fr-FR', 'fr-CA', 'fr'],
  'ht': ['ht-HT', 'ht'],
};

class _ListenButtonState extends State<ListenButton> {
  final _tts = FlutterTts();
  String? _locale;
  bool _speaking = false;

  @override
  void initState() {
    super.initState();
    _pickVoice();
    _tts.setCompletionHandler(() {
      if (mounted) setState(() => _speaking = false);
    });
    _tts.setCancelHandler(() {
      if (mounted) setState(() => _speaking = false);
    });
    _tts.setErrorHandler((_) {
      if (mounted) setState(() => _speaking = false);
    });
  }

  @override
  void didUpdateWidget(ListenButton old) {
    super.didUpdateWidget(old);
    if (old.language != widget.language) _pickVoice();
    if (old.text != widget.text && _speaking) {
      _tts.stop();
      setState(() => _speaking = false);
    }
  }

  Future<void> _pickVoice() async {
    String? found;
    for (final locale in _locales[widget.language] ?? const <String>[]) {
      try {
        final ok = await _tts.isLanguageAvailable(locale);
        if (ok == true || ok == 1) {
          found = locale;
          break;
        }
      } catch (_) {
        break; // no speech engine at all
      }
    }
    if (mounted) setState(() => _locale = found);
  }

  @override
  void dispose() {
    _tts.stop();
    super.dispose();
  }

  Future<void> _toggle() async {
    if (_speaking) {
      await _tts.stop();
      setState(() => _speaking = false);
      return;
    }
    await _tts.setLanguage(_locale!);
    await _tts.setSpeechRate(0.45);
    setState(() => _speaking = true);
    await _tts.speak(widget.text);
  }

  @override
  Widget build(BuildContext context) {
    if (_locale == null || widget.text.isEmpty) return const SizedBox.shrink();
    return OutlinedButton.icon(
      onPressed: _toggle,
      icon: Icon(_speaking ? Icons.stop : Icons.volume_up, size: 18),
      label: Text(_speaking ? 'Stop' : 'Listen'),
    );
  }
}
