import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../providers/places_provider.dart';
import '../../providers/push_provider.dart';
import '../shared/actions.dart';

/// Turns alerts about the saved places on and off. Not there on a phone that
/// cannot receive them.
class NotificationSwitch extends ConsumerStatefulWidget {
  const NotificationSwitch({super.key});

  @override
  ConsumerState<NotificationSwitch> createState() => _NotificationSwitchState();
}

class _NotificationSwitchState extends ConsumerState<NotificationSwitch> {
  bool _busy = false;

  Future<void> _toggle() async {
    setState(() => _busy = true);
    final message = await _switchOver();
    if (!mounted) return;
    setState(() => _busy = false);
    showMessage(context, message);
  }

  /// Returns what to tell the person.
  Future<String> _switchOver() async {
    final push = ref.read(pushServiceProvider);
    if (push.isWanted) {
      await push.disable();
      return 'Notifications off. You will no longer be alerted about your places.';
    }
    final places = ref.read(savedPlacesProvider).map((saved) => saved.place);
    final problem = await push.enable(places);
    return problem ?? 'Notifications on. You will be alerted when the risk rises at your places.';
  }

  @override
  Widget build(BuildContext context) {
    final push = ref.watch(pushServiceProvider);
    if (!push.isAvailable) return const SizedBox.shrink();
    return TextButton.icon(
      onPressed: _busy ? null : _toggle,
      icon: Icon(push.isWanted ? Icons.notifications_active : Icons.notifications_none, size: 18),
      label: Text(push.isWanted ? 'Notifications on' : 'Notify me when risk rises'),
    );
  }
}
