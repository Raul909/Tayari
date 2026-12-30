import 'report_status.dart';

/// A community report as everyone sees it, with the advice others have given.
class PostedReport {
  PostedReport.fromJson(Map<String, dynamic> json)
    : id = json['id'] as int,
      basinId = json['basin_id'] as String? ?? '',
      status = ReportStatus.fromCode(json['status'] as String?),
      description = json['description'] as String? ?? '',
      reporterName = json['reporter_name'] as String? ?? '',
      photoPath = json['photo_url'] as String?,
      submittedAt = DateTime.tryParse('${json['submitted_at']}')?.toLocal(),
      advice = [
        for (final advice in json['advice'] as List? ?? const [])
          ReportAdvice.fromJson(Map<String, dynamic>.from(advice as Map)),
      ];

  final int id;
  final String basinId;
  final ReportStatus? status;
  final String description;
  final String reporterName;

  /// The photo's path on the server.
  final String? photoPath;
  final DateTime? submittedAt;
  final List<ReportAdvice> advice;
}

/// What someone suggested in answer to a report.
class ReportAdvice {
  ReportAdvice.fromJson(Map<String, dynamic> json)
    : message = json['message'] as String? ?? '',
      author = (json['author_name'] ?? json['author_role'] ?? 'Responder') as String;

  final String message;
  final String author;
}
