import 'package:flutter/foundation.dart';
import 'package:flutter_image_compress/flutter_image_compress.dart';
import 'package:isar/isar.dart';
import 'package:path_provider/path_provider.dart';

import '../models/report.dart';
import '../models/report_status.dart';
import 'api/report_api.dart';

/// Community reports made on this phone. Each is saved here first, so nothing
/// is lost without a signal, and marked as sent once the server has it.
class ReportQueue {
  ReportQueue(this._api, this._isar);

  final ReportApi _api;
  final Isar _isar;

  Future<void> add({
    required String basinId,
    required ReportStatus status,
    required double latitude,
    required double longitude,
    required String photoPath,
  }) async {
    final report = CommunityReport()
      ..basinId = basinId
      ..latitude = latitude
      ..longitude = longitude
      ..status = status.label
      ..compressedPhotoPath = await _compress(photoPath)
      ..createdAt = DateTime.now();
    await _isar.writeTxn(() => _isar.communityReports.put(report));
  }

  /// Sends every report still waiting. One that fails stays for next time.
  Future<void> upload() async {
    final waiting = await _isar.communityReports.where().isSyncedEqualTo(false).findAll();
    for (final report in waiting) {
      try {
        await _api.upload(report);
        report.isSynced = true;
        await _isar.writeTxn(() => _isar.communityReports.put(report));
      } catch (error) {
        debugPrint('Could not upload report ${report.id}; will retry. $error');
      }
    }
  }

  /// Makes the photo small enough for a weak signal, about 100 kB.
  static Future<String> _compress(String photoPath) async {
    final folder = await getApplicationDocumentsDirectory();
    final compressed = await FlutterImageCompress.compressAndGetFile(
      photoPath,
      '${folder.path}/compressed_${DateTime.now().millisecondsSinceEpoch}.jpg',
      quality: 50,
      minWidth: 800,
      minHeight: 800,
    );
    return compressed?.path ?? photoPath;
  }
}
