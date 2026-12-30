import 'package:flutter/material.dart';

/// A small spinner, for inside buttons and beside text.
class Spinner extends StatelessWidget {
  const Spinner({super.key, this.size = 18, this.color});

  /// White, for a filled button that is busy.
  const Spinner.onButton({super.key}) : size = 20, color = Colors.white;

  final double size;
  final Color? color;

  @override
  Widget build(BuildContext context) => SizedBox.square(
    dimension: size,
    child: CircularProgressIndicator(strokeWidth: 2, color: color),
  );
}
