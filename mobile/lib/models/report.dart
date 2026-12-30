import 'package:isar/isar.dart';

part 'report.g.dart';

/// A community report made on this phone, queued until it has been uploaded.
/// For reports read from the server, see PostedReport.
@collection
class CommunityReport {
  Id id = Isar.autoIncrement;

  late String basinId;
  late double latitude;
  late double longitude;

  /// The label of a ReportStatus: "Water rising".
  late String status;

  /// The compressed photo, as a path on this phone.
  late String compressedPhotoPath;

  late DateTime createdAt;

  @Index()
  bool isSynced = false;
}
