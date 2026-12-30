import 'package:isar/isar.dart';

import 'risk_level.dart';

part 'basin.g.dart';

/// A monitored river basin, kept on the phone.
@collection
class Basin {
  Basin();

  /// Reads a basin from the API's list (BasinSummary in the backend).
  factory Basin.fromJson(Map<String, dynamic> json) => Basin()
    ..basinId = json['id'] as String
    ..name = json['name'] as String
    ..river = json['river'] as String
    ..country = json['country'] as String
    ..latitude = (json['latitude'] as num).toDouble()
    ..longitude = (json['longitude'] as num).toDouble()
    ..currentDischarge = (json['current_discharge'] as num? ?? 0).toDouble()
    ..currentRisk = json['current_risk'] as String? ?? 'LOW'
    ..floodProbability = (json['flood_probability'] as num?)?.toDouble();

  Id id = Isar.autoIncrement;

  @Index(unique: true, replace: true)
  late String basinId;

  late String name;
  late String river;
  late String country;

  late double latitude;
  late double longitude;

  late double currentDischarge;
  late String currentRisk; // LOW, MODERATE, HIGH, EXTREME

  double? floodProbability;

  @ignore
  RiskLevel get level => RiskLevel.parse(currentRisk);
}
