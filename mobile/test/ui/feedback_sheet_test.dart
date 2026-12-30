import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:tayari_mobile/models/user_feedback.dart';
import 'package:tayari_mobile/providers/api_providers.dart';
import 'package:tayari_mobile/providers/storage_providers.dart';
import 'package:tayari_mobile/services/api/feedback_api.dart';
import 'package:tayari_mobile/ui/feedback/feedback_sheet.dart';
import 'package:tayari_mobile/ui/theme.dart';

class _FakeFeedback extends FeedbackApi {
  _FakeFeedback() : super(() => null);

  final sent = <UserFeedback>[];

  @override
  Future<void> send(UserFeedback feedback) async => sent.add(feedback);
}

void main() {
  final api = _FakeFeedback();

  Future<void> open(WidgetTester tester) async {
    api.sent.clear();
    SharedPreferences.setMockInitialValues({});
    final prefs = await SharedPreferences.getInstance();
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          sharedPrefsProvider.overrideWithValue(prefs),
          feedbackApiProvider.overrideWithValue(api),
        ],
        child: MaterialApp(
          theme: buildTayariTheme(),
          home: Scaffold(
            body: Builder(
              builder: (context) => TextButton(
                onPressed: () => showFeedbackSheet(context),
                child: const Text('Open'),
              ),
            ),
          ),
        ),
      ),
    );
    await tester.tap(find.text('Open'));
    await tester.pumpAndSettle();
  }

  Future<void> submit(WidgetTester tester) async {
    await tester.ensureVisible(find.byType(FilledButton));
    await tester.tap(find.byType(FilledButton));
    await tester.pump();
  }

  testWidgets('a rating is needed, a comment is not', (tester) async {
    await open(tester);
    await submit(tester);
    expect(find.text('Choose a rating from 1 to 5.'), findsOneWidget);

    await tester.tap(find.text('4'));
    await submit(tester);
    expect(api.sent.single.rating, 4);
    expect(api.sent.single.context, isEmpty);
    expect(find.text('Thank you'), findsOneWidget);
    await tester.pumpAndSettle(const Duration(seconds: 3));
    expect(find.text('Thank you'), findsNothing);
  });

  testWidgets('a problem report says which phone and version it is about', (tester) async {
    await open(tester);
    await tester.tap(find.text('Report a problem'));
    await tester.pumpAndSettle();
    await submit(tester);
    expect(find.text('Say what went wrong in a few words.'), findsOneWidget);

    await tester.enterText(find.byType(TextField).first, 'The map is blank');
    await submit(tester);
    final report = api.sent.single;
    expect((report.kind, report.rating), (FeedbackKind.bug, null));
    expect(report.context.keys, ['app', 'device', 'screen', 'time']);
    await tester.pumpAndSettle(const Duration(seconds: 3));
  });
}
