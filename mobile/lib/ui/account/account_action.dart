import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../providers/auth_provider.dart';
import '../shared/actions.dart';
import '../theme.dart';
import 'auth_dialog.dart';

/// App-bar account button. Sign-in is optional: signed out it opens the
/// sign-in dialog; signed in it shows the account and a sign-out action.
class AccountAction extends ConsumerWidget {
  const AccountAction({super.key});

  Future<void> _signOut(BuildContext context, WidgetRef ref) async {
    await ref.read(authServiceProvider).signOut();
    if (context.mounted) showMessage(context, 'Signed out.');
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final user = ref.watch(authUserProvider).valueOrNull;
    if (user == null) {
      return IconButton(
        icon: const Icon(Icons.account_circle_outlined),
        tooltip: 'Sign in',
        onPressed: () => showAuthDialog(context),
      );
    }

    return PopupMenuButton<void>(
      tooltip: 'Account',
      icon: const Icon(Icons.account_circle, color: AppColors.accent),
      itemBuilder: (_) => [
        PopupMenuItem(enabled: false, child: _SignedInAs(user.label)),
        const PopupMenuDivider(),
        PopupMenuItem(
          onTap: () => _signOut(context, ref),
          child: const Row(
            children: [
              Icon(Icons.logout, size: 18, color: AppColors.textSecondary),
              SizedBox(width: 10),
              Text('Sign out'),
            ],
          ),
        ),
      ],
    );
  }
}

class _SignedInAs extends StatelessWidget {
  const _SignedInAs(this.name);

  final String name;

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      const Text('Signed in as', style: TextStyle(fontSize: 11, color: AppColors.textMuted)),
      const SizedBox(height: 2),
      Text(
        name,
        style: const TextStyle(
          fontSize: 13.5,
          fontWeight: FontWeight.w600,
          color: AppColors.textPrimary,
        ),
      ),
    ],
  );
}
