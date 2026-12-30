import 'package:flutter/material.dart';

import '../../models/user_prefs.dart';

/// Who advice is written for.
class RoleDropdown extends StatelessWidget {
  const RoleDropdown({
    super.key,
    required this.value,
    required this.label,
    required this.onChanged,
    this.contentPadding,
  });

  final String value;
  final String label;
  final ValueChanged<String> onChanged;
  final EdgeInsetsGeometry? contentPadding;

  @override
  Widget build(BuildContext context) => _Dropdown(
    value: value,
    label: label,
    onChanged: onChanged,
    contentPadding: contentPadding,
    options: {for (final role in kRoleOptions) role.value: role.label},
  );
}

/// Which language advice is written in.
class LanguageDropdown extends StatelessWidget {
  const LanguageDropdown({
    super.key,
    required this.value,
    required this.label,
    required this.onChanged,
    this.languages = kLanguageOptions,
    this.contentPadding,
  });

  final String value;
  final String label;
  final ValueChanged<String> onChanged;
  final List<LanguageOption> languages;
  final EdgeInsetsGeometry? contentPadding;

  @override
  Widget build(BuildContext context) => _Dropdown(
    value: value,
    label: label,
    onChanged: onChanged,
    contentPadding: contentPadding,
    options: {for (final language in languages) language.value: language.optionLabel},
  );
}

/// A dropdown that always has a choice. [options] maps each value to its name.
class _Dropdown extends StatelessWidget {
  const _Dropdown({
    required this.value,
    required this.label,
    required this.onChanged,
    required this.options,
    required this.contentPadding,
  });

  final String value;
  final String label;
  final ValueChanged<String> onChanged;
  final Map<String, String> options;
  final EdgeInsetsGeometry? contentPadding;

  @override
  Widget build(BuildContext context) => DropdownButtonFormField<String>(
    initialValue: value,
    isExpanded: true,
    decoration: InputDecoration(labelText: label, contentPadding: contentPadding),
    items: [
      for (final option in options.entries)
        DropdownMenuItem(value: option.key, child: Text(option.value)),
    ],
    onChanged: (choice) {
      if (choice != null && choice != value) onChanged(choice);
    },
  );
}
