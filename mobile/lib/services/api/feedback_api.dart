import 'package:dio/dio.dart';

import '../../models/user_feedback.dart';
import 'api_dio.dart';
import 'api_error.dart';
import 'form_submit.dart';

/// Feedback and problem reports for the Tayari team.
class FeedbackApi {
  FeedbackApi(SessionToken token) : _dio = apiDio(token: token);

  final Dio _dio;

  /// Emails the feedback from the phone and has the server record it. If the
  /// email fails the server is asked to send it instead, and stores it either
  /// way. Throws an [ApiException] when neither worked.
  Future<void> send(UserFeedback feedback) async {
    if (await emailFeedback(feedback)) {
      _record(feedback, emailSent: true).ignore();
      return;
    }
    try {
      await _record(feedback, emailSent: false);
    } on DioException catch (error) {
      final status = error.response?.statusCode ?? 0;
      final wasRejected = status >= 400 && status < 500;
      throw ApiException(
        wasRejected
            ? serverMessage(error) ?? 'Feedback rejected: $status'
            : 'Could not send it. Check your connection and try again.',
      );
    }
  }

  Future<void> _record(UserFeedback feedback, {required bool emailSent}) => _dio.post<void>(
    '/feedback',
    data: {
      'kind': feedback.kind.name,
      'rating': feedback.rating,
      'subject': feedback.kind == FeedbackKind.bug ? 'Bug' : 'Feedback',
      'comment': feedback.comment,
      'contact': feedback.contact.isEmpty ? null : feedback.contact,
      'context': feedback.context.isEmpty ? null : feedback.context,
      'email_sent': emailSent,
    },
  );
}
