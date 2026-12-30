import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../models/place.dart';
import '../../providers/places_provider.dart';
import '../shared/actions.dart';

/// Adds a place to "Your places", or takes it out again.
class SavePlaceButton extends ConsumerWidget {
  const SavePlaceButton(this.place, {super.key});

  final Place place;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final isSaved = ref.watch(
      savedPlacesProvider.select((places) => places.any((saved) => saved.place.isSameSpot(place))),
    );
    return OutlinedButton.icon(
      onPressed: () async {
        final places = ref.read(savedPlacesProvider.notifier);
        try {
          await (isSaved ? places.remove(place) : places.save(place));
        } catch (_) {
          if (!context.mounted) return;
          showMessage(context, 'Could not update your places. Check your connection.');
        }
      },
      icon: Icon(isSaved ? Icons.bookmark_added : Icons.bookmark_border, size: 18),
      label: Text(isSaved ? 'Saved' : 'Save place'),
    );
  }
}
