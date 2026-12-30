import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:tayari_mobile/providers/auth_provider.dart';
import 'package:tayari_mobile/providers/storage_providers.dart';
import 'package:tayari_mobile/services/api/api_error.dart';
import 'package:tayari_mobile/services/auth_service.dart';
import 'package:tayari_mobile/ui/account/auth_dialog.dart';
import 'package:tayari_mobile/ui/theme.dart';

class _FakeAuth extends AuthService {
  _FakeAuth(super.prefs);

  final calls = <String>[];

  @override
  Future<void> signIn(String email, String password) async {
    calls.add('sign in $email');
    if (password == 'wrong') throw const ApiException('Wrong email or password.');
  }

  @override
  Future<void> signUp(
    String email,
    String password, {
    required String displayName,
    required String role,
    required String language,
  }) async => calls.add('sign up $email $displayName $role $language');

  @override
  Future<void> resetPassword(String email) async => calls.add('reset $email');
}

void main() {
  late _FakeAuth auth;

  Future<void> open(WidgetTester tester) async {
    SharedPreferences.setMockInitialValues({'pref_role': 'farmer', 'pref_language': 'so'});
    final prefs = await SharedPreferences.getInstance();
    auth = _FakeAuth(prefs);
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          sharedPrefsProvider.overrideWithValue(prefs),
          authServiceProvider.overrideWithValue(auth),
        ],
        child: MaterialApp(
          theme: buildTayariTheme(),
          home: Builder(
            builder: (context) =>
                TextButton(onPressed: () => showAuthDialog(context), child: const Text('Open')),
          ),
        ),
      ),
    );
    await tester.tap(find.text('Open'));
    await tester.pumpAndSettle();
  }

  Future<void> submit(WidgetTester tester, String label) async {
    final button = find.widgetWithText(ElevatedButton, label);
    await tester.ensureVisible(button);
    await tester.tap(button);
    await tester.pumpAndSettle();
  }

  testWidgets('signing in shows what went wrong, and closes when it works', (tester) async {
    await open(tester);
    await submit(tester, 'Sign In');
    expect(find.text('Enter a valid email address.'), findsOneWidget);
    expect(auth.calls, isEmpty);

    await tester.enterText(find.byType(TextField).at(0), ' ayen@example.com ');
    await tester.enterText(find.byType(TextField).at(1), 'wrong');
    await submit(tester, 'Sign In');
    expect(find.text('Wrong email or password.'), findsOneWidget);

    await tester.enterText(find.byType(TextField).at(1), 'right');
    await submit(tester, 'Sign In');
    expect(auth.calls.last, 'sign in ayen@example.com');
    expect(find.byType(Dialog), findsNothing);
  });

  testWidgets('a new account needs eight characters, and starts with the choices made here', (
    tester,
  ) async {
    await open(tester);
    await tester.tap(find.text('Create Account'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField).at(0), 'Ayen');
    await tester.enterText(find.byType(TextField).at(1), 'ayen@example.com');
    await tester.enterText(find.byType(TextField).at(2), '1234567');
    await submit(tester, 'Create Account');
    expect(find.text('Password must be at least 8 characters.'), findsOneWidget);

    await tester.enterText(find.byType(TextField).at(2), '12345678');
    await submit(tester, 'Create Account');
    expect(auth.calls, ['sign up ayen@example.com Ayen farmer so']);
  });

  testWidgets('a forgotten password asks only for the email', (tester) async {
    await open(tester);
    await tester.ensureVisible(find.text('Forgot password?'));
    await tester.tap(find.text('Forgot password?'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField), 'ayen@example.com');
    await submit(tester, 'Send reset link');
    expect(auth.calls, ['reset ayen@example.com']);
    expect(find.text('Check your email'), findsOneWidget);
  });
}
