import 'place.dart';

/// A place someone keeps an eye on. [id] is the server's id for an account
/// place, or null for one kept only on this phone.
class SavedPlace {
  const SavedPlace(this.place, {this.id});

  factory SavedPlace.fromJson(Map<String, dynamic> json) =>
      SavedPlace(Place.fromJson(json), id: json['id'] as int?);

  final Place place;
  final int? id;

  Map<String, dynamic> toJson() => {'id': id, ...place.toJson()};
}
