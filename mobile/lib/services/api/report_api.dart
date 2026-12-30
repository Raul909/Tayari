import 'dart:io' show File;

import 'package:dio/dio.dart';

import '../../models/posted_report.dart';
import '../../models/report.dart';
import '../../models/report_status.dart';
import 'api_dio.dart';

/// Community reports from the rivers, and the advice people give each other.
class ReportApi {
  final Dio _dio = apiDio(
    connectTimeout: const Duration(seconds: 10),
    receiveTimeout: const Duration(seconds: 10),
  );

  /// The latest reports from every basin, newest first.
  Future<List<PostedReport>> latest() async {
    final response = await _dio.get<List<dynamic>>('/reports', queryParameters: {'limit': 100});
    return [
      for (final report in response.data!.reversed)
        PostedReport.fromJson(Map<String, dynamic>.from(report as Map)),
    ];
  }

  /// Answer a report with advice; returns the report with it added.
  Future<PostedReport> giveAdvice(int reportId, String message, {required String role}) async {
    final response = await _dio.post<Map<String, dynamic>>(
      '/reports/$reportId/advice',
      data: {'message': message, 'author_role': role},
    );
    return PostedReport.fromJson(response.data!);
  }

  /// Send a queued report with its photo. If that fails, the photo may be the
  /// reason, so the report itself is sent on its own.
  Future<void> upload(CommunityReport report) async {
    final fields = {
      'basin_id': report.basinId,
      'status': (ReportStatus.fromLabel(report.status) ?? ReportStatus.waterRising).code,
      'latitude': report.latitude,
      'longitude': report.longitude,
    };
    try {
      final photo = File(report.compressedPhotoPath);
      await _dio.post<void>(
        '/reports/upload',
        data: FormData.fromMap({
          ...fields,
          if (await photo.exists())
            'photo': await MultipartFile.fromFile(photo.path, filename: 'report_${report.id}.jpg'),
        }),
      );
    } catch (_) {
      await _dio.post<void>('/reports', data: fields);
    }
  }

  /// Why the reports could not be loaded. A failure of the server is said to
  /// be one, so nobody is told to check a connection that is fine.
  static String describeError(Object error) {
    if (error is DioException) {
      if ((error.response?.statusCode ?? 0) >= 500) {
        return 'The reports service is temporarily unavailable — it may be '
            'starting up. Please try again in a moment.';
      }
      switch (error.type) {
        case DioExceptionType.connectionTimeout:
        case DioExceptionType.receiveTimeout:
        case DioExceptionType.sendTimeout:
          return 'The server took too long to respond. Please try again in a moment.';
        case DioExceptionType.connectionError:
          break;
        default:
          return 'Could not load reports. Please try again shortly.';
      }
    }
    return 'Could not load reports. Check your connection and retry.';
  }
}
