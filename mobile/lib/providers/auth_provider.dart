import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../services/auth_service.dart';

/// Singleton auth wrapper.
final authServiceProvider = Provider<AuthService>((ref) => AuthService());

/// The current signed-in user (null when signed out). Starts with the session
/// restored from the phone, so a returning user shows as signed in on the
/// first frame, then follows every sign-in and sign-out.
final authUserProvider = StreamProvider<TayariUser?>((ref) {
  return ref.watch(authServiceProvider).userChanges;
});
