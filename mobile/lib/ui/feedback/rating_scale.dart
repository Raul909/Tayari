import 'package:flutter/material.dart';

import '../../models/user_feedback.dart';
import '../theme.dart';

/// Five numbered buttons, with words for the two ends.
class RatingScale extends StatelessWidget {
  const RatingScale({super.key, required this.value, required this.onChanged});

  final int? value;
  final ValueChanged<int> onChanged;

  @override
  Widget build(BuildContext context) => Column(
    children: [
      Row(
        children: [
          for (final rating in kRatingLabels.keys) ...[
            if (rating > 1) const SizedBox(width: 6),
            Expanded(child: _button(rating)),
          ],
        ],
      ),
      const SizedBox(height: 6),
      // Every button already says its own label to a screen reader.
      ExcludeSemantics(
        child: Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            for (final label in [kRatingLabels.values.first, kRatingLabels.values.last])
              Text(label, style: const TextStyle(fontSize: 12, color: AppColors.textMuted)),
          ],
        ),
      ),
    ],
  );

  Widget _button(int rating) {
    final isSelected = rating == value;
    return Semantics(
      button: true,
      selected: isSelected,
      label: '$rating, ${kRatingLabels[rating]}',
      excludeSemantics: true,
      child: InkWell(
        onTap: () => onChanged(rating),
        borderRadius: BorderRadius.circular(4),
        child: Container(
          height: 48,
          alignment: Alignment.center,
          decoration: BoxDecoration(
            color: isSelected ? AppColors.accent : AppColors.surface,
            borderRadius: BorderRadius.circular(4),
            border: Border.all(color: isSelected ? AppColors.accent : AppColors.borderStrong),
          ),
          child: Text(
            '$rating',
            style: TextStyle(
              fontSize: 16,
              fontWeight: FontWeight.w600,
              color: isSelected ? Colors.white : AppColors.textPrimary,
            ),
          ),
        ),
      ),
    );
  }
}
