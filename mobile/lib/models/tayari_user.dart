/// The signed-in account, as Tayari's API describes it.
class TayariUser {
  const TayariUser({
    required this.id,
    this.email,
    this.displayName,
    this.preferredRole = 'general',
    this.preferredLanguage = 'en',
  });

  factory TayariUser.fromJson(Map<String, dynamic> json) => TayariUser(
    id: json['id'] as String,
    email: json['email'] as String?,
    displayName: json['display_name'] as String?,
    preferredRole: json['preferred_role'] as String? ?? 'general',
    preferredLanguage: json['preferred_language'] as String? ?? 'en',
  );

  final String id;
  final String? email;
  final String? displayName;
  final String preferredRole;
  final String preferredLanguage;

  /// What to call them: their name, otherwise their email.
  String get label {
    final name = displayName?.trim() ?? '';
    return name.isNotEmpty ? name : email ?? 'Signed in';
  }

  Map<String, dynamic> toJson() => {
    'id': id,
    'email': email,
    'display_name': displayName,
    'preferred_role': preferredRole,
    'preferred_language': preferredLanguage,
  };
}
