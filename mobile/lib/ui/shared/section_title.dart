import 'package:flutter/material.dart';

/// The heading over a part of a screen.
class SectionTitle extends StatelessWidget {
  const SectionTitle(this.text, {super.key, this.gap = 8});

  final String text;

  /// The space under it.
  final double gap;

  @override
  Widget build(BuildContext context) => Padding(
    padding: EdgeInsets.only(bottom: gap),
    child: Text(text, style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w600)),
  );
}
