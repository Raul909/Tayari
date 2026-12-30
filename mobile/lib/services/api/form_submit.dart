import 'package:dio/dio.dart';

import '../../models/user_feedback.dart';

/// FormSubmit's alias for the feedback inbox, issued when the form was
/// activated for tayari.pages.dev. Using it instead of the address keeps the
/// inbox out of the APK. Same alias as the backend and the web app.
const _endpoint = 'https://formsubmit.co/ajax/bc7b96d4113e366589fd2e528232a340';

/// The website the form is registered to. FormSubmit refuses a request that
/// does not come from it.
const _website = 'https://tayari.pages.dev';

/// Emails feedback to the team straight from the phone, because FormSubmit
/// refuses requests from the server's datacenter. True only when FormSubmit
/// confirms delivery; never throws.
Future<bool> emailFeedback(UserFeedback feedback) async {
  final subject = feedback.kind == FeedbackKind.bug ? 'Problem report' : 'Feedback';
  final rating = _ratingText(feedback.rating);
  try {
    final response = await Dio().post<dynamic>(
      _endpoint,
      data: {
        'rating': rating,
        'subject': subject,
        'message': _message(feedback, subject, rating),
        '_subject': 'Tayari $subject ($rating)',
        if (feedback.contact.isNotEmpty) '_replyto': feedback.contact,
      },
      options: Options(headers: {'Origin': _website, 'Referer': '$_website/'}),
    );
    // Failures are reported in the body: an unactivated form still answers
    // 200, with {"success": "false"}.
    final data = response.data;
    return data is Map && data['success'].toString().toLowerCase() == 'true';
  } catch (_) {
    return false;
  }
}

String _ratingText(int? rating) =>
    rating == null ? 'Not rated' : '$rating/5 – ${kRatingLabels[rating]}';

String _message(UserFeedback feedback, String subject, String rating) {
  final details = [for (final entry in feedback.context.entries) '${entry.key}: ${entry.value}'];
  return [
    '$subject from the Tayari app',
    'Rating: $rating\nReply to: ${feedback.contact.isEmpty ? 'not given' : feedback.contact}',
    feedback.comment.isEmpty ? 'No comment provided.' : feedback.comment,
    if (details.isNotEmpty) 'Details\n${details.join('\n')}',
  ].join('\n\n');
}
