enum FeedbackKind { feedback, bug }

/// A plain 1–5 scale: numbers mean the same thing on every phone and in every
/// culture, and the words say what the scale runs from and to.
const kRatingLabels = <int, String>{
  1: 'Very poor',
  2: 'Poor',
  3: 'Okay',
  4: 'Good',
  5: 'Very good',
};

/// What someone tells the Tayari team about the app.
class UserFeedback {
  const UserFeedback({
    required this.kind,
    this.rating,
    this.comment = '',
    this.contact = '',
    this.context = const {},
  });

  final FeedbackKind kind;

  /// From 1 to 5; see [kRatingLabels].
  final int? rating;
  final String comment;

  /// An email address for a reply, or empty.
  final String contact;

  /// The app version and the phone, for a problem report.
  final Map<String, String> context;
}
