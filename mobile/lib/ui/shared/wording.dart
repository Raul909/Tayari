import '../../models/user_prefs.dart';

/// "just now", "5 min ago", "2 h ago", "3 days ago".
String timeAgo(DateTime time) {
  final age = DateTime.now().difference(time);
  if (age.inMinutes < 1) return 'just now';
  if (age.inHours < 1) return '${age.inMinutes} min ago';
  if (age.inDays < 1) return '${age.inHours} h ago';
  return '${plural(age.inDays, 'day')} ago';
}

/// "1 day", "2 days".
String plural(int count, String noun) => '$count $noun${count == 1 ? '' : 's'}';

/// "1,240,000".
String withThousands(int number) =>
    '$number'.replaceAllMapped(RegExp(r'(\d)(?=(\d{3})+$)'), (match) => '${match[1]},');

/// Why advice is not in the language someone asked for.
String languageFallbackNote({required String requested, required String delivered}) =>
    'Could not be written reliably in ${languageOption(requested).label}, '
    'so it is shown in ${languageOption(delivered).label}.';
