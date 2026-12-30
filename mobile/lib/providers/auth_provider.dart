import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../models/tayari_user.dart';
import '../services/api/api_dio.dart';
import '../services/auth_service.dart';
import 'storage_providers.dart';

/// Sign-in. Starts with the session saved on the phone and confirms it with
/// the server in the background; offline, the person simply stays signed in.
final authServiceProvider = Provider<AuthService>(
  (ref) => AuthService(ref.watch(sharedPrefsProvider))..refresh(),
);

/// The signed-in user, or null. A returning user shows as signed in on the
/// first frame; after that it follows every sign-in and sign-out.
final authUserProvider = StreamProvider<TayariUser?>(
  (ref) => ref.watch(authServiceProvider).userChanges,
);

/// Reads the current session token, for clients that make requests as the
/// signed-in person.
final sessionTokenProvider = Provider<SessionToken>((ref) {
  final auth = ref.watch(authServiceProvider);
  return () => auth.token;
});
