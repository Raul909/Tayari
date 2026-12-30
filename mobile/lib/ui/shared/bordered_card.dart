import 'package:flutter/material.dart';

import '../../models/risk_level.dart';
import '../theme.dart';

/// A plain box with a thin border, as wide as the space it is given.
class BorderedCard extends StatelessWidget {
  const BorderedCard({
    super.key,
    required this.child,
    this.padding = const EdgeInsets.all(16),
    this.radius = 10,
    this.color = AppColors.surface,
    this.borderColor = AppColors.border,
  });

  /// Tinted with the colour of a risk level.
  BorderedCard.risk(
    RiskLevel level, {
    super.key,
    required this.child,
    this.padding = const EdgeInsets.all(16),
    this.radius = 10,
  }) : color = AppColors.risk(level).withValues(alpha: 0.10),
       borderColor = AppColors.risk(level).withValues(alpha: 0.35);

  final Widget child;
  final EdgeInsetsGeometry padding;
  final double radius;
  final Color color;
  final Color borderColor;

  @override
  Widget build(BuildContext context) => Container(
    width: double.infinity,
    padding: padding,
    decoration: BoxDecoration(
      color: color,
      borderRadius: BorderRadius.circular(radius),
      border: Border.all(color: borderColor),
    ),
    // Rows that can be tapped draw their ripple on the nearest Material; without
    // one here it would be hidden under the card's own colour.
    child: Material(type: MaterialType.transparency, child: child),
  );
}
