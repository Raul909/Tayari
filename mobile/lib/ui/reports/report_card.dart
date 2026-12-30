import 'package:flutter/material.dart';

import '../../models/posted_report.dart';
import '../../models/report_status.dart';
import '../../services/api/api_address.dart';
import '../shared/bordered_card.dart';
import '../theme.dart';
import 'advice_field.dart';

/// One community report: the photo, what was seen and where, and the advice
/// others have given.
class ReportCard extends StatelessWidget {
  const ReportCard({
    super.key,
    required this.report,
    required this.basinName,
    required this.onUpdated,
  });

  final PostedReport report;
  final String basinName;

  /// Someone gave advice; the report now includes it.
  final ValueChanged<PostedReport> onUpdated;

  @override
  Widget build(BuildContext context) => BorderedCard(
    radius: 12,
    padding: EdgeInsets.zero,
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        if (report.photoPath case final path?) _Photo('$serverAddress$path'),
        Padding(
          padding: const EdgeInsets.all(12),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              _statusLine(),
              const SizedBox(height: 6),
              Text(basinName, style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 14)),
              if (report.description.isNotEmpty) ...[
                const SizedBox(height: 4),
                Text(
                  report.description,
                  style: const TextStyle(color: AppColors.textSecondary, fontSize: 13),
                ),
              ],
              if (report.reporterName.isNotEmpty) ...[
                const SizedBox(height: 4),
                Text(
                  'by ${report.reporterName}',
                  style: const TextStyle(color: AppColors.textMuted, fontSize: 12),
                ),
              ],
              if (report.advice.isNotEmpty) const SizedBox(height: 10),
              for (final advice in report.advice) _GivenAdvice(advice),
              const SizedBox(height: 8),
              AdviceField(report: report, onSent: onUpdated),
            ],
          ),
        ),
      ],
    ),
  );

  Widget _statusLine() {
    final submittedAt = report.submittedAt;
    return Row(
      children: [
        _StatusTag(report.status),
        const Spacer(),
        if (submittedAt != null)
          Text(
            _dayAndTime(submittedAt),
            style: const TextStyle(color: AppColors.textMuted, fontSize: 11),
          ),
      ],
    );
  }

  /// "23/12 09:05".
  static String _dayAndTime(DateTime time) {
    String twoDigits(int number) => '$number'.padLeft(2, '0');
    return '${time.day}/${time.month} ${twoDigits(time.hour)}:${twoDigits(time.minute)}';
  }
}

class _Photo extends StatelessWidget {
  const _Photo(this.url);

  final String url;

  @override
  Widget build(BuildContext context) => ClipRRect(
    borderRadius: const BorderRadius.vertical(top: Radius.circular(12)),
    child: Image.network(
      url,
      height: 160,
      width: double.infinity,
      fit: BoxFit.cover,
      errorBuilder: (_, _, _) => const SizedBox.shrink(),
    ),
  );
}

class _StatusTag extends StatelessWidget {
  const _StatusTag(this.status);

  final ReportStatus? status;

  @override
  Widget build(BuildContext context) {
    final color = switch (status) {
      ReportStatus.evacuating => AppColors.riskExtreme,
      ReportStatus.roadFlooded => AppColors.riskHigh,
      ReportStatus.waterRising => AppColors.riskModerate,
      ReportStatus.allClear => AppColors.riskLow,
      null => AppColors.textMuted,
    };
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(6),
        border: Border.all(color: color),
      ),
      child: Text(
        status?.label ?? 'Report',
        style: TextStyle(color: color, fontSize: 11, fontWeight: FontWeight.w700),
      ),
    );
  }
}

class _GivenAdvice extends StatelessWidget {
  const _GivenAdvice(this.advice);

  final ReportAdvice advice;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(bottom: 6),
    child: BorderedCard(
      radius: 8,
      color: AppColors.surfaceSunken,
      padding: const EdgeInsets.all(10),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(advice.message, style: const TextStyle(fontSize: 13)),
          const SizedBox(height: 3),
          Text(advice.author, style: const TextStyle(fontSize: 11, color: AppColors.textMuted)),
        ],
      ),
    ),
  );
}
