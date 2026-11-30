import 'dart:io' show File, Platform;
import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart' show kIsWeb, kReleaseMode;

import '../models/report.dart';
import 'edge_fallback.dart';
import 'groq_service.dart';

/// Maps the app's human-readable report status to the backend enum value
/// (backend ReportStatus: water_rising | road_flooded | evacuating | all_clear).
const _statusToApi = {
  'Water rising': 'water_rising',
  'Road flooded': 'road_flooded',
  'Evacuating': 'evacuating',
  'All clear': 'all_clear',
};

class ApiClient {
  final Dio _dio;

  ApiClient() : _dio = Dio(BaseOptions(
    baseUrl: _resolveBaseUrl(),
    connectTimeout: const Duration(seconds: 10),
    receiveTimeout: const Duration(seconds: 10),
  )) {
    _dio.interceptors.add(EdgeFallback(_dio));
    // Log request/response only in debug builds. In the release APK this would
    // spend cycles stringifying every request and leak advisory/report payloads
    // into logcat for no benefit.
    if (!kReleaseMode) {
      _dio.interceptors.add(LogInterceptor(requestBody: true, responseBody: true));
    }
  }

  /// The deployed backend, through the edge gateway (see [EdgeFallback]).
  /// Release builds (the distributed APK) always target this — an end user's
  /// phone has no local dev server to reach.
  static const _productionBaseUrl = '$kEdgeBase/api';

  /// Resolves the backend base URL:
  ///   1. An explicit `--dart-define=API_BASE_URL=...` always wins.
  ///   2. Release builds default to the deployed production backend.
  ///   3. Debug/profile builds default to the local dev server. The host
  ///      loopback differs by platform: the Android emulator reaches the host
  ///      machine at 10.0.2.2, everything else at 127.0.0.1.
  static String _resolveBaseUrl() {
    const override = String.fromEnvironment('API_BASE_URL');
    if (override.isNotEmpty) return override;
    if (kReleaseMode) return _productionBaseUrl;
    if (!kIsWeb && Platform.isAndroid) return 'http://10.0.2.2:8000/api';
    return 'http://127.0.0.1:8000/api';
  }

  /// Base URL for static assets (report photos) — API base without `/api`.
  static String get assetBaseUrl =>
      _resolveBaseUrl().replaceFirst(RegExp(r'/api$'), '');

  Future<List<dynamic>> getBasins() async {
    final response = await _dio.get('/basins');
    return response.data;
  }

  /// Fetch community reports (newest last), optionally for a single basin.
  Future<List<dynamic>> getReports({String? basinId, int limit = 100}) async {
    final response = await _dio.get('/reports', queryParameters: {
      'basin_id': ?basinId,
      'limit': limit,
    });
    return response.data;
  }

  /// Attach advice to a community report; returns the updated report.
  Future<Map<String, dynamic>> postAdvice(
    int reportId, {
    required String message,
    String? authorName,
    String? authorRole,
  }) async {
    final response = await _dio.post('/reports/$reportId/advice', data: {
      'message': message,
      if (authorName != null && authorName.isNotEmpty) 'author_name': authorName,
      if (authorRole != null && authorRole.isNotEmpty) 'author_role': authorRole,
    });
    return response.data;
  }

  Future<Map<String, dynamic>> getForecast(
      String basinId, String role, String language) async {
    final response = await _dio.get(
      '/forecasts/$basinId',
      queryParameters: {
        'role': role,
        'language': language,
      },
    );
    return response.data;
  }

  /// Upload a queued community report to the backend, including the compressed
  /// photo as a multipart file. Falls back to the JSON-only endpoint if the
  /// multipart upload fails (e.g. older backend without /reports/upload).
  Future<void> uploadReport(CommunityReport report) async {
    final apiStatus = _statusToApi[report.status] ?? 'water_rising';

    // Try the multipart endpoint first (sends the actual photo binary).
    try {
      final formData = FormData.fromMap({
        'basin_id': report.basinId,
        'status': apiStatus,
        'latitude': report.latitude,
        'longitude': report.longitude,
      });

      // Attach the compressed photo if the file exists on disk.
      final photoFile = File(report.compressedPhotoPath);
      if (await photoFile.exists()) {
        formData.files.add(MapEntry(
          'photo',
          await MultipartFile.fromFile(
            report.compressedPhotoPath,
            filename: 'report_${report.id}.jpg',
          ),
        ));
      }

      await _dio.post('/reports/upload', data: formData);
      return; // Success — done.
    } catch (_) {
      // Multipart failed; fall back to JSON-only endpoint below.
    }

    // Fallback: JSON-only (no photo binary, matches the original endpoint).
    await _dio.post('/reports', data: {
      'basin_id': report.basinId,
      'status': apiStatus,
      'latitude': report.latitude,
      'longitude': report.longitude,
    });
  }

  /// Fetch the AI-generated advisory for a basin from the backend.
  /// Falls back to direct Groq API call if the backend is unreachable.
  Future<Map<String, dynamic>?> getAdvisory(
      String basinId, String role, String language) async {
    try {
      final response = await _dio.get(
        '/advisory/$basinId',
        queryParameters: {'role': role, 'language': language},
      );
      return response.data;
    } catch (e) {
      // Backend unreachable — try direct Groq API as fallback
      return _getAdvisoryViaGroq(basinId, role, language);
    }
  }

  /// Ask a follow-up question about a basin's advisory. Mirrors the web chat:
  /// the backend caps a session at 5 user questions and returns how many
  /// remain. Online-only — throws if the backend can't be reached (the UI
  /// surfaces that as a retry-able error, since there's no offline chat model).
  ///
  /// [sessionMessages] is the prior turns as `[{role: 'user'|'ai', content}]`,
  /// NOT including the message being sent now. Returns the raw response
  /// `{reply, messages_remaining}`.
  Future<Map<String, dynamic>> sendChatMessage(
    String basinId,
    String message, {
    required String role,
    required String language,
    List<Map<String, String>> sessionMessages = const [],
    String? userId,
  }) async {
    final response = await _dio.post('/chat/$basinId', data: {
      'message': message,
      'role': role,
      'language': language,
      'session_messages': sessionMessages,
      'user_id': userId,
    });
    return response.data as Map<String, dynamic>;
  }

  /// FormSubmit's alias for the feedback inbox, issued when the form was
  /// activated for tayari.pages.dev. Using it instead of the address keeps the
  /// inbox out of the APK. Same alias as the backend and the web app.
  static const _formsubmitEndpoint =
      'https://formsubmit.co/ajax/bc7b96d4113e366589fd2e528232a340';

  /// FormSubmit.co rejects requests without a browser-style referring origin
  /// (still HTTP 200, but body {"success": "false"}). Send the Tayari web
  /// origin the activated form is registered against so the POST is accepted.
  static const _formsubmitOrigin = 'https://tayari.pages.dev';

  /// Human-readable labels for the 1–5 opinion rating, matching the web app
  /// and backend so an email reads the same wherever the feedback came from.
  static const _ratingLabels = {
    1: '1/5 – Very poor',
    2: '2/5 – Poor',
    3: '3/5 – Okay',
    4: '4/5 – Good',
    5: '5/5 – Very good',
  };

  /// Submit user feedback (opinion rating + optional subject/comment).
  ///
  /// The email goes straight from the phone to FormSubmit.co, which refuses
  /// requests from the backend's datacenter address. The backend is then told,
  /// with `email_sent`, so it records the feedback without sending the email a
  /// second time; that call is best-effort.
  ///
  /// If FormSubmit fails, the backend is asked to deliver it instead — it
  /// tries, and stores the feedback either way, so nothing is lost. A 4xx from
  /// the backend (e.g. an out-of-range rating) is a real rejection and is
  /// surfaced to the caller.
  Future<void> submitFeedback({
    String kind = 'feedback',
    int? rating,
    String? comment,
    String? contact,
    Map<String, String>? context,
    String? token,
  }) async {
    final body = {
      'kind': kind,
      'rating': rating,
      'subject': kind == 'bug' ? 'Bug' : 'Feedback',
      'comment': comment,
      'contact': (contact == null || contact.isEmpty) ? null : contact,
      'context': context,
    };
    final options = Options(headers: token == null ? null : {'Authorization': 'Bearer $token'});

    if (await _deliverViaFormSubmit(kind, rating, comment, contact, context)) {
      _dio.post('/feedback', data: {...body, 'email_sent': true}, options: options).ignore();
      return;
    }

    try {
      await _dio.post('/feedback', data: {...body, 'email_sent': false}, options: options);
    } on DioException catch (e) {
      final status = e.response?.statusCode;
      if (status != null && status >= 400 && status < 500) {
        final data = e.response?.data;
        final detail = data is Map ? data['detail']?.toString() : null;
        throw Exception(detail ?? 'Feedback rejected: $status');
      }
      throw Exception('Could not send it. Check your connection and try again.');
    }
  }

  /// Post feedback straight to FormSubmit.co. True only when FormSubmit
  /// confirms delivery; never throws.
  Future<bool> _deliverViaFormSubmit(String kind, int? rating, String? comment,
      String? contact, Map<String, String>? context) async {
    final ratingText = rating == null ? 'Not rated' : (_ratingLabels[rating] ?? '$rating');
    final subjectText = kind == 'bug' ? 'Problem report' : 'Feedback';
    final commentText = (comment == null || comment.isEmpty) ? 'No comment provided.' : comment;
    final details = (context ?? const {}).entries.map((e) => '${e.key}: ${e.value}').join('\n');
    final message = '$subjectText from the Tayari app\n\n'
        'Rating: $ratingText\n'
        'Reply to: ${(contact == null || contact.isEmpty) ? 'not given' : contact}\n\n'
        '$commentText${details.isEmpty ? '' : '\n\nDetails\n$details'}';

    try {
      // A fresh Dio so the app's `/api` baseUrl isn't prepended to the
      // absolute FormSubmit.co URL, and the app-wide interceptors don't apply.
      final res = await Dio().post(
        _formsubmitEndpoint,
        data: {
          'rating': ratingText,
          'subject': subjectText,
          'message': message,
          '_subject': 'Tayari $subjectText ($ratingText)',
          if (contact != null && contact.isNotEmpty) '_replyto': contact,
        },
        options: Options(headers: {
          // Without a referring origin FormSubmit refuses the POST.
          'Origin': _formsubmitOrigin,
          'Referer': '$_formsubmitOrigin/',
        }),
      );
      // FormSubmit reports real failures in the body, not the HTTP status: an
      // unactivated form or a missing origin returns 200 with
      // {"success":"false"}.
      final data = res.data;
      return data is Map && data['success'].toString().toLowerCase() == 'true';
    } catch (_) {
      return false;
    }
  }

  /// Direct Groq API fallback for advisory generation.
  Future<Map<String, dynamic>?> _getAdvisoryViaGroq(
      String basinId, String role, String language) async {
    if (!GroqService.isAvailable) return null;

    final groq = GroqService();
    final advisory = await groq.generateAdvisory(
      basinName: basinId,
      riverName: basinId,
      country: 'East Africa',
      riskLevel: 'MODERATE',
      probability: 0.5,
      populationAtRisk: 5000,
      role: role,
      language: language,
    );

    if (advisory != null) {
      return {'advisory': advisory};
    }
    return null;
  }
}
