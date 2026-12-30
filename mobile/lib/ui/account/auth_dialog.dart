import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../providers/auth_provider.dart';
import '../../providers/prefs_provider.dart';
import '../../services/api/api_error.dart';
import '../shared/bordered_card.dart';
import '../shared/labelled.dart';
import '../shared/spinner.dart';
import '../theme.dart';

/// Opens the optional sign-in dialog: Sign In and Create Account tabs, and a
/// forgotten-password form. Nothing in Tayari needs an account, so it can be
/// closed at any time (the ×, or a tap outside).
Future<void> showAuthDialog(BuildContext context) =>
    showDialog<void>(context: context, builder: (_) => const _AuthDialog());

enum _View {
  signIn('Sign In'),
  register('Create Account'),
  forgot('Send reset link'),
  resetSent('');

  const _View(this.submitLabel);

  final String submitLabel;
}

class _AuthDialog extends ConsumerStatefulWidget {
  const _AuthDialog();

  @override
  ConsumerState<_AuthDialog> createState() => _AuthDialogState();
}

class _AuthDialogState extends ConsumerState<_AuthDialog> {
  /// The server's rule for a new password.
  static const _shortestPassword = 8;

  final _email = TextEditingController();
  final _password = TextEditingController();
  final _name = TextEditingController();
  _View _view = _View.signIn;
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    _email.dispose();
    _password.dispose();
    _name.dispose();
    super.dispose();
  }

  void _show(_View view) => setState(() {
    _view = view;
    _error = null;
  });

  /// What is wrong with the form, for mistakes the server need not be asked
  /// about.
  String? _mistake() {
    if (!_email.text.contains('@')) return 'Enter a valid email address.';
    if (_view == _View.register && _password.text.length < _shortestPassword) {
      return 'Password must be at least $_shortestPassword characters.';
    }
    if (_view == _View.signIn && _password.text.isEmpty) return 'Enter your password.';
    return null;
  }

  Future<void> _submit() async {
    final mistake = _mistake();
    setState(() {
      _error = mistake;
      _busy = mistake == null;
    });
    if (mistake != null) return;
    try {
      await _send();
    } on ApiException catch (problem) {
      if (mounted) setState(() => _error = problem.message);
    } catch (_) {
      if (mounted) {
        setState(() => _error = 'Something went wrong. Check your connection and try again.');
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _send() async {
    final auth = ref.read(authServiceProvider);
    final email = _email.text.trim();
    if (_view == _View.forgot) {
      await auth.resetPassword(email);
      if (mounted) _show(_View.resetSent);
      return;
    }
    if (_view == _View.register) {
      final prefs = ref.read(userPrefsProvider);
      await auth.signUp(
        email,
        _password.text,
        displayName: _name.text.trim(),
        role: prefs.role,
        language: prefs.language,
      );
    } else {
      await auth.signIn(email, _password.text);
    }
    if (mounted) Navigator.of(context).pop();
  }

  @override
  Widget build(BuildContext context) => Dialog(
    backgroundColor: AppColors.paper,
    insetPadding: const EdgeInsets.all(24),
    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
    child: ConstrainedBox(
      constraints: const BoxConstraints(maxWidth: 420),
      child: SingleChildScrollView(
        child: Stack(
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(22, 24, 22, 22),
              child: _view == _View.resetSent
                  ? _ResetSent(email: _email.text.trim(), onBack: () => _show(_View.signIn))
                  : _form(),
            ),
            Positioned(
              top: 4,
              right: 4,
              child: IconButton(
                icon: const Icon(Icons.close, size: 22),
                color: AppColors.textMuted,
                tooltip: 'Close',
                onPressed: () => Navigator.of(context).pop(),
              ),
            ),
          ],
        ),
      ),
    ),
  );

  Widget _form() {
    final error = _error;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      mainAxisSize: MainAxisSize.min,
      children: [
        const _Intro(),
        if (_view == _View.signIn) const _OldAccountNote(),
        const SizedBox(height: 16),
        if (_view == _View.forgot)
          const Padding(
            padding: EdgeInsets.only(bottom: 14),
            child: Text(
              "Enter your email and we'll send you a link to reset your password.",
              style: TextStyle(color: AppColors.textSecondary, fontSize: 13),
            ),
          )
        else
          _tabs(),
        if (error != null) _ErrorBanner(error),
        if (_view == _View.register) ...[
          Labelled(
            'Display name',
            child: TextField(
              controller: _name,
              textCapitalization: TextCapitalization.words,
              decoration: const InputDecoration(hintText: 'e.g. Ayen from Bor'),
            ),
          ),
          const SizedBox(height: 14),
        ],
        Labelled(
          'Email',
          child: TextField(
            controller: _email,
            keyboardType: TextInputType.emailAddress,
            autofillHints: const [AutofillHints.email],
            decoration: const InputDecoration(hintText: 'you@example.com'),
          ),
        ),
        if (_view != _View.forgot) ...[
          const SizedBox(height: 14),
          Labelled(
            'Password',
            child: TextField(
              controller: _password,
              obscureText: true,
              decoration: InputDecoration(
                hintText: _view == _View.register ? 'At least $_shortestPassword characters' : null,
              ),
              onSubmitted: (_) {
                if (!_busy) _submit();
              },
            ),
          ),
        ],
        if (_view == _View.signIn) _forgotLink(),
        const SizedBox(height: 18),
        ElevatedButton(
          onPressed: _busy ? null : _submit,
          child: _busy ? const Spinner.onButton() : Text(_view.submitLabel),
        ),
        if (_view == _View.forgot) ...[
          const SizedBox(height: 10),
          OutlinedButton(
            onPressed: _busy ? null : () => _show(_View.signIn),
            child: const Text('Back to Sign In'),
          ),
        ],
      ],
    );
  }

  Widget _tabs() => Padding(
    padding: const EdgeInsets.only(bottom: 18),
    child: Row(
      children: [
        for (final view in const [_View.signIn, _View.register]) ...[
          if (view == _View.register) const SizedBox(width: 8),
          Expanded(
            child: _Tab(label: view.submitLabel, isActive: view == _view, onTap: () => _show(view)),
          ),
        ],
      ],
    ),
  );

  Widget _forgotLink() => Align(
    alignment: Alignment.centerRight,
    child: TextButton(
      onPressed: () => _show(_View.forgot),
      style: TextButton.styleFrom(
        padding: const EdgeInsets.symmetric(vertical: 4),
        minimumSize: Size.zero,
        tapTargetSize: MaterialTapTargetSize.shrinkWrap,
        foregroundColor: AppColors.accent,
      ),
      child: const Text('Forgot password?', style: TextStyle(fontSize: 12.5)),
    ),
  );
}

class _Intro extends StatelessWidget {
  const _Intro();

  @override
  Widget build(BuildContext context) => const Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      Text('Tayari account', style: TextStyle(fontSize: 20, fontWeight: FontWeight.w600)),
      SizedBox(height: 2),
      Text(
        'Everything in Tayari works without an account. With one, your places, '
        'preferences and conversations with the assistant follow you to any device.',
        style: TextStyle(color: AppColors.textMuted, fontSize: 12.5, height: 1.4),
      ),
    ],
  );
}

class _OldAccountNote extends StatelessWidget {
  const _OldAccountNote();

  @override
  Widget build(BuildContext context) => const Padding(
    padding: EdgeInsets.only(top: 10),
    child: BorderedCard(
      radius: 4,
      color: AppColors.surfaceSunken,
      padding: EdgeInsets.all(10),
      child: Text(
        'Made an account before 30 November 2026? Those accounts could not be moved to '
        "Tayari's new sign-in, so please create a new one. It takes a few seconds.",
        style: TextStyle(fontSize: 12.5, color: AppColors.textSecondary, height: 1.4),
      ),
    ),
  );
}

class _Tab extends StatelessWidget {
  const _Tab({required this.label, required this.isActive, required this.onTap});

  final String label;
  final bool isActive;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => GestureDetector(
    onTap: onTap,
    child: Container(
      padding: const EdgeInsets.symmetric(vertical: 10),
      alignment: Alignment.center,
      decoration: BoxDecoration(
        color: isActive ? AppColors.accent.withValues(alpha: 0.12) : AppColors.surface,
        borderRadius: BorderRadius.circular(8),
        border: Border.all(
          color: isActive ? AppColors.accent : AppColors.border,
          width: isActive ? 1.5 : 1,
        ),
      ),
      child: Text(
        label,
        style: TextStyle(
          color: isActive ? AppColors.accent : AppColors.textSecondary,
          fontWeight: isActive ? FontWeight.w700 : FontWeight.w500,
          fontSize: 13.5,
        ),
      ),
    ),
  );
}

class _ErrorBanner extends StatelessWidget {
  const _ErrorBanner(this.message);

  final String message;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(bottom: 14),
    child: BorderedCard(
      radius: 8,
      color: AppColors.riskHigh.withValues(alpha: 0.10),
      borderColor: AppColors.riskHigh.withValues(alpha: 0.4),
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
      child: Text(
        message,
        style: const TextStyle(color: AppColors.riskHigh, fontSize: 12.5, height: 1.35),
      ),
    ),
  );
}

class _ResetSent extends StatelessWidget {
  const _ResetSent({required this.email, required this.onBack});

  final String email;
  final VoidCallback onBack;

  @override
  Widget build(BuildContext context) => Column(
    mainAxisSize: MainAxisSize.min,
    children: [
      const SizedBox(height: 8),
      const CircleAvatar(
        radius: 26,
        backgroundColor: AppColors.riskLow,
        child: Icon(Icons.mark_email_read_outlined, color: Colors.white, size: 28),
      ),
      const SizedBox(height: 16),
      const Text('Check your email', style: TextStyle(fontSize: 17, fontWeight: FontWeight.w700)),
      const SizedBox(height: 8),
      Text(
        "We've sent a password reset link to $email.",
        textAlign: TextAlign.center,
        style: const TextStyle(color: AppColors.textSecondary, fontSize: 13.5),
      ),
      const SizedBox(height: 20),
      SizedBox(
        width: double.infinity,
        child: OutlinedButton(onPressed: onBack, child: const Text('Back to Sign In')),
      ),
    ],
  );
}
