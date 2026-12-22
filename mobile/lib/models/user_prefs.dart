import 'dart:ui' show PlatformDispatcher;

// The owner's personal choices, stored on-device.
//
// These drive what the app shows by default: which audience the advisories are
// written for, which language they arrive in, and which basin matters most to
// this phone's owner. Mirrors the roles/languages offered by the web dashboard
// and the backend enums so the same choice means the same thing everywhere.

class RoleOption {
  final String value;
  final String label;
  const RoleOption(this.value, this.label);
}

class LanguageOption {
  final String value;

  /// The English name, for sentences ("shown in Persian instead").
  final String label;

  /// The language's own name, for the buttons a reader taps: someone who
  /// reads only Bengali can find "বাংলা"; they cannot find "Bengali".
  final String native;

  const LanguageOption(this.value, this.label, this.native);

  /// "Español (Spanish)" in lists; just "English" when the two are the same.
  String get optionLabel => native == label ? label : '$native ($label)';
}

/// Canonical audience roles — must match backend UserRole values.
const kRoleOptions = <RoleOption>[
  RoleOption('general', 'General public'),
  RoleOption('farmer', 'Farmer'),
  RoleOption('pastoralist', 'Herder / pastoralist'),
  RoleOption('fisher', 'Fisher / boat operator'),
  RoleOption('outdoor_worker', 'Outdoor / construction worker'),
  RoleOption('driver', 'Driver / transport'),
  RoleOption('trader', 'Shopkeeper / trader'),
  RoleOption('health_worker', 'Health worker'),
  RoleOption('teacher', 'Teacher'),
  RoleOption('student', 'Student'),
  RoleOption('caregiver', 'Parent / carer'),
  RoleOption('traveller', 'Visitor / traveller'),
  RoleOption('community_leader', 'Community leader'),
  // Value kept from when it read "County officer", so saved settings still match.
  RoleOption('county_officer', 'Local official'),
];

/// Canonical languages — must match backend Language values. Each passed the
/// accuracy evaluation in docs/language-accuracy.md.
const kLanguageOptions = <LanguageOption>[
  LanguageOption('en', 'English', 'English'),
  LanguageOption('so', 'Somali', 'Soomaali'),
  LanguageOption('sw', 'Swahili', 'Kiswahili'),
  LanguageOption('ar', 'Arabic', 'العربية'),
  LanguageOption('hi', 'Hindi', 'हिन्दी'),
  LanguageOption('bn', 'Bengali', 'বাংলা'),
  LanguageOption('ur', 'Urdu', 'اردو'),
  LanguageOption('ne', 'Nepali', 'नेपाली'),
  LanguageOption('ta', 'Tamil', 'தமிழ்'),
  LanguageOption('zh', 'Chinese', '中文'),
  LanguageOption('ja', 'Japanese', '日本語'),
  LanguageOption('id', 'Indonesian', 'Bahasa Indonesia'),
  LanguageOption('fil', 'Filipino', 'Filipino'),
  LanguageOption('vi', 'Vietnamese', 'Tiếng Việt'),
  LanguageOption('th', 'Thai', 'ไทย'),
  LanguageOption('tr', 'Turkish', 'Türkçe'),
  LanguageOption('fa', 'Persian', 'فارسی'),
  LanguageOption('ps', 'Pashto', 'پښتو'),
  LanguageOption('es', 'Spanish', 'Español'),
  LanguageOption('pt', 'Portuguese', 'Português'),
  LanguageOption('fr', 'French', 'Français'),
  LanguageOption('ht', 'Haitian Creole', 'Kreyòl ayisyen'),
];

/// Written right to left.
const kRtlLanguages = {'ar', 'ur', 'fa', 'ps'};

/// Languages Tayari no longer writes, mapped to the one their readers are now
/// served in (mirrors RETIRED_LANGUAGES in the backend), so a setting saved by
/// an older version still names a language the app can show.
const kRetiredLanguages = <String, String>{
  'aa': 'en', 'am': 'en', 'om': 'en', 'dsh': 'en',
  'din': 'ar', 'luy': 'sw', 'tuv': 'sw',
  'ha': 'en', 'mg': 'fr', 'my': 'en', 'ny': 'en',
};

/// A stored language code as one Tayari still writes; English if unknown.
String canonicalLanguage(String? code) {
  final c = (code ?? '').trim().toLowerCase();
  if (kLanguageOptions.any((o) => o.value == c)) return c;
  return kRetiredLanguages[c] ?? 'en';
}

/// The phone's own language when Tayari writes it, otherwise English, so a
/// first launch on a Bengali phone opens in Bengali.
String deviceLanguage() {
  for (final locale in PlatformDispatcher.instance.locales) {
    final code = switch (locale.languageCode.toLowerCase()) {
      'tl' => 'fil', // Tagalog, as older Android names Filipino
      'in' => 'id', // Indonesian, as older Android names it
      final other => other,
    };
    if (kLanguageOptions.any((o) => o.value == code)) return code;
  }
  return 'en';
}

/// Locally relevant languages per basin (mother-tongue first), mirroring
/// `languages` in the backend's basins.json. Falls back to English for any
/// unlisted basin. The Ethiopian basins are English only until a language
/// spoken there passes the accuracy evaluation.
const kBasinLanguages = <String, List<String>>{
  'shabelle': ['so', 'en'],
  'juba': ['so', 'en'],
  'tana': ['sw', 'en'],
  'nzoia': ['sw', 'en'],
  'awash': ['en'],
  'white_nile': ['ar', 'en'],
  'blue_nile': ['ar', 'en'],
  'omo': ['en'],
};

List<LanguageOption> languageOptionsForBasin(String? basinId) {
  final codes = kBasinLanguages[basinId] ?? const ['en'];
  return [
    for (final code in codes)
      kLanguageOptions.firstWhere(
        (o) => o.value == code,
        orElse: () => LanguageOption(code, code, code),
      ),
  ];
}

class UserPrefs {
  final String role;
  final String language;

  /// The basin this owner cares about most; pinned to the top of the list.
  /// Null until the owner picks one.
  final String? homeBasinId;

  const UserPrefs({
    required this.role,
    required this.language,
    this.homeBasinId,
  });

  static const defaults = UserPrefs(role: 'general', language: 'en');

  UserPrefs copyWith({
    String? role,
    String? language,
    String? homeBasinId,
    bool clearHome = false,
  }) {
    return UserPrefs(
      role: role ?? this.role,
      language: language ?? this.language,
      homeBasinId: clearHome ? null : (homeBasinId ?? this.homeBasinId),
    );
  }

  static String roleLabel(String value) => kRoleOptions
      .firstWhere((o) => o.value == value, orElse: () => kRoleOptions.first)
      .label;

  static String languageLabel(String value) => kLanguageOptions
      .firstWhere((o) => o.value == value, orElse: () => kLanguageOptions.first)
      .label;
}
