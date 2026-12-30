/// What someone reports seeing at a river.
enum ReportStatus {
  waterRising('water_rising', 'Water rising'),
  roadFlooded('road_flooded', 'Road flooded'),
  evacuating('evacuating', 'Evacuating'),
  allClear('all_clear', 'All clear');

  const ReportStatus(this.code, this.label);

  /// The backend's name for it.
  final String code;

  /// For people, and for reports waiting on the phone: versions up to 1.16
  /// queued them under this name, so it must not change.
  final String label;

  static ReportStatus? fromCode(String? code) =>
      values.where((status) => status.code == code).firstOrNull;

  static ReportStatus? fromLabel(String label) =>
      values.where((status) => status.label == label).firstOrNull;
}
