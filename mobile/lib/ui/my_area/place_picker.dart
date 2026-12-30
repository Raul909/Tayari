import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:geolocator/geolocator.dart';

import '../../models/place.dart';
import '../../providers/api_providers.dart';
import '../../services/location_service.dart';
import '../shared/spinner.dart';
import '../theme.dart';

/// Choosing a place to check: by name, or where the phone is.
///
/// The text field belongs to the screen, which empties it when a place is
/// chosen some other way.
class PlacePicker extends ConsumerStatefulWidget {
  const PlacePicker({
    super.key,
    required this.search,
    required this.isFirstPlace,
    required this.onPick,
    required this.onError,
  });

  final TextEditingController search;

  /// Nothing is shown yet, so "Use my location" is the main thing to do.
  final bool isFirstPlace;
  final ValueChanged<Place> onPick;

  /// The phone could not be located, with the reason, or null on a new try.
  final ValueChanged<String?> onError;

  @override
  ConsumerState<PlacePicker> createState() => _PlacePickerState();
}

class _PlacePickerState extends ConsumerState<PlacePicker> {
  static const _typingPause = Duration(milliseconds: 350);

  Timer? _pause;
  String _query = '';
  List<Place> _results = const [];
  bool _searching = false;
  bool _locating = false;

  @override
  void initState() {
    super.initState();
    widget.search.addListener(_onSearchChanged);
  }

  @override
  void dispose() {
    widget.search.removeListener(_onSearchChanged);
    _pause?.cancel();
    super.dispose();
  }

  /// Called for every change to the field, including just moving the cursor.
  void _onSearchChanged() {
    final query = widget.search.text.trim();
    if (query == _query) return;
    _query = query;
    _pause?.cancel();
    final isLongEnough = query.length >= 2;
    setState(() {
      _searching = isLongEnough;
      if (!isLongEnough) _results = const [];
    });
    if (isLongEnough) _pause = Timer(_typingPause, () => _search(query));
  }

  Future<void> _search(String query) async {
    var found = const <Place>[];
    try {
      found = await ref.read(hazardApiProvider).search(query);
    } catch (_) {
      // Offline: no results.
    }
    if (!mounted || query != _query) return;
    setState(() {
      _results = found;
      _searching = false;
    });
  }

  Future<void> _useMyLocation() async {
    widget.onError(null);
    setState(() => _locating = true);
    try {
      final position = await findPhone(
        settings: const LocationSettings(
          accuracy: LocationAccuracy.low,
          timeLimit: Duration(seconds: 15),
        ),
      );
      if (!mounted) return;
      widget.onPick(
        Place(
          latitude: double.parse(position.latitude.toStringAsFixed(4)),
          longitude: double.parse(position.longitude.toStringAsFixed(4)),
        ),
      );
    } on LocationUnavailable catch (reason) {
      if (mounted) widget.onError(reason.message);
    } catch (_) {
      if (mounted) widget.onError('Could not find your location. Search instead.');
    } finally {
      if (mounted) setState(() => _locating = false);
    }
  }

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      TextField(
        controller: widget.search,
        textInputAction: TextInputAction.search,
        onSubmitted: (_) {
          if (_results.isNotEmpty) widget.onPick(_results.first);
        },
        decoration: InputDecoration(
          hintText: 'Search a town or city',
          prefixIcon: const Icon(Icons.search),
          suffixIcon: _suffix(),
        ),
      ),
      const SizedBox(height: 8),
      SizedBox(height: 48, child: _locationButton()),
      if (_results.isNotEmpty) _resultList(),
    ],
  );

  Widget? _suffix() {
    if (_searching) return const Padding(padding: EdgeInsets.all(14), child: Spinner(size: 16));
    if (_query.isEmpty) return null;
    return IconButton(
      icon: const Icon(Icons.close),
      tooltip: 'Clear',
      onPressed: () {
        widget.search.clear();
        FocusScope.of(context).unfocus();
      },
    );
  }

  Widget _locationButton() {
    final button = widget.isFirstPlace ? FilledButton.icon : OutlinedButton.icon;
    return button(
      onPressed: _locating ? null : _useMyLocation,
      icon: const Icon(Icons.my_location),
      label: Text(_locating ? 'Finding you…' : 'Use my location'),
    );
  }

  Widget _resultList() => Card(
    margin: const EdgeInsets.only(top: 6),
    child: Column(
      children: [
        for (final place in _results)
          ListTile(
            leading: const Icon(Icons.place_outlined),
            title: Text(place.name ?? place.label),
            subtitle: Text(
              [?place.admin1, ?place.country].join(', '),
              style: const TextStyle(color: AppColors.textMuted),
            ),
            onTap: () => widget.onPick(place),
          ),
      ],
    ),
  );
}
