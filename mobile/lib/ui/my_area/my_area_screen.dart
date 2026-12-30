import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../models/hazard_profile.dart';
import '../../models/place.dart';
import '../../providers/api_providers.dart';
import '../../providers/places_provider.dart';
import '../../services/api/hazard_api.dart';
import '../account/account_action.dart';
import '../hazard/hazard_detail_screen.dart';
import '../shared/actions.dart';
import '../shared/hazard_meta.dart';
import '../theme.dart';
import 'assistant_card.dart';
import 'hazard_tile.dart';
import 'place_picker.dart';
import 'placeholders.dart';
import 'saved_places_list.dart';
import 'summary_banner.dart';

/// "What threatens where I am?" — the app's home tab, for anywhere on Earth,
/// using the same assessment as the web dashboard.
class MyAreaScreen extends ConsumerStatefulWidget {
  const MyAreaScreen({super.key});

  @override
  ConsumerState<MyAreaScreen> createState() => _MyAreaScreenState();
}

class _MyAreaScreenState extends ConsumerState<MyAreaScreen> {
  final _search = TextEditingController();

  Place? _place;
  HazardProfile? _profile;
  bool _loading = false;
  String? _error;

  /// Which request is the latest, so a slow answer for a place someone has
  /// already left is dropped.
  int _request = 0;

  @override
  void initState() {
    super.initState();
    // The last answer is shown at once and refreshed behind it.
    final cache = ref.read(hazardCacheProvider);
    final place = cache.place;
    if (place == null) return;
    _place = place;
    _profile = cache.profile;
    WidgetsBinding.instance.addPostFrameCallback((_) => _load(place));
  }

  @override
  void dispose() {
    _search.dispose();
    super.dispose();
  }

  void _pick(Place place) {
    _search.clear();
    FocusScope.of(context).unfocus();
    _load(place);
  }

  Future<void> _load(Place place) async {
    final request = ++_request;
    final cache = ref.read(hazardCacheProvider);
    setState(() {
      // Keep showing the old result only while refreshing the same place.
      if (_place?.isSameSpot(place) != true) _profile = null;
      _place = place;
      _loading = true;
      _error = null;
    });
    await cache.savePlace(place);

    try {
      final profile = await ref.read(hazardApiProvider).profile(place);
      if (!mounted || request != _request) return;
      final named = place.withServerLocation(profile.location);
      setState(() {
        _profile = profile;
        _place = named;
      });
      await cache.savePlace(named);
      await cache.saveProfile(profile);
      if (!mounted) return;
      await ref.read(seenLevelsProvider.notifier).see(named, profile.overallRisk);
      _retrySavedPlaces();
    } catch (error) {
      if (!mounted || request != _request) return;
      setState(() => _error = HazardApi.describeError(error));
    } finally {
      if (mounted && request == _request) setState(() => _loading = false);
    }
  }

  /// The levels of the saved places may have failed while there was no signal.
  void _retrySavedPlaces() {
    if (mounted && ref.read(placeLevelsProvider).hasError) ref.invalidate(placeLevelsProvider);
  }

  void _open(HazardRisk risk) {
    final profile = _profile;
    final place = _place;
    if (profile == null || place == null) return;
    openScreen(context, HazardDetailScreen(risk: risk, place: place, languages: profile.languages));
  }

  @override
  Widget build(BuildContext context) {
    // A notification asked to open a place.
    ref.listen(openPlaceRequestProvider, (_, place) {
      if (place == null) return;
      ref.read(openPlaceRequestProvider.notifier).state = null;
      _pick(place);
    });

    final place = _place;
    final profile = _profile;
    final error = _error;
    return Scaffold(
      appBar: AppBar(title: const Text('My area'), actions: const [AccountAction()]),
      body: RefreshIndicator(
        onRefresh: () async {
          if (place != null) await _load(place);
        },
        child: ListView(
          padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
          physics: const AlwaysScrollableScrollPhysics(),
          children: [
            PlacePicker(
              search: _search,
              isFirstPlace: place == null,
              onPick: _pick,
              onError: (message) => setState(() => _error = message),
            ),
            SavedPlacesList(current: place, onSelect: _pick),
            const SizedBox(height: 12),
            if (place != null) _ShownPlace(place),
            if (error != null) ...[
              const SizedBox(height: 12),
              LoadingProblem(error, onRetry: place == null ? null : () => _load(place)),
            ],
            const SizedBox(height: 12),
            if (place == null && !_loading) MyAreaIntro(onPick: _pick),
            if (profile == null && _loading) const LoadingHazards(),
            if (place != null && profile != null) ..._results(place, profile),
          ],
        ),
      ),
    );
  }

  /// Separate children of the list, so those below the fold are only built,
  /// and the assistant only loaded, when someone scrolls to them.
  List<Widget> _results(Place place, HazardProfile profile) => [
    SummaryBanner(place: place, profile: profile, isUpdating: _loading, onOpen: _open),
    const SizedBox(height: 16),
    Text(
      '${profile.hazards.length} hazards checked · tap one for what to do',
      style: const TextStyle(fontSize: 12.5, color: AppColors.textSecondary),
    ),
    const SizedBox(height: 8),
    for (final risk in profile.hazards) HazardTile(risk: risk, onTap: () => _open(risk)),
    if (profile.screenedOut.isNotEmpty) ...[
      const SizedBox(height: 8),
      Text(
        'Not relevant here: '
        '${profile.screenedOut.map((hazard) => hazardMeta(hazard).short).join(', ')}. '
        'Tayari checked and found no physical basis for these at this location.',
        style: const TextStyle(fontSize: 12.5, color: AppColors.textMuted),
      ),
    ],
    // The key resets the card for a new place, but not when the server
    // gives this one its name.
    AssistantCard(key: ValueKey(place.key), place: place),
  ];
}

class _ShownPlace extends StatelessWidget {
  const _ShownPlace(this.place);

  final Place place;

  @override
  Widget build(BuildContext context) => Text.rich(
    TextSpan(
      children: [
        const TextSpan(
          text: 'Showing  ',
          style: TextStyle(color: AppColors.textMuted),
        ),
        TextSpan(
          text: place.label,
          style: const TextStyle(fontWeight: FontWeight.w600),
        ),
      ],
    ),
    style: const TextStyle(fontSize: 14, color: AppColors.textPrimary),
  );
}
