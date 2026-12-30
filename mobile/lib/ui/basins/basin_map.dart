import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:maplibre_gl/maplibre_gl.dart';

import '../../models/basin.dart';
import '../../providers/basin_provider.dart';
import '../theme.dart';

/// A map with a pin for each basin, in the colour of its risk.
class BasinMap extends ConsumerStatefulWidget {
  const BasinMap({super.key, required this.onOpen});

  /// A pin was tapped.
  final ValueChanged<Basin> onOpen;

  @override
  ConsumerState<BasinMap> createState() => BasinMapState();
}

class BasinMapState extends ConsumerState<BasinMap> {
  /// Where the monitored basins are, in East Africa.
  static const _start = CameraPosition(target: LatLng(2, 42), zoom: 5);
  static const _style = 'https://tiles.openfreemap.org/styles/positron';

  MapLibreMapController? _controller;
  bool _styleLoaded = false;

  /// Which basin each pin stands for, by the pin's id.
  final _basinOfPin = <String, Basin>{};

  @override
  void dispose() {
    _controller?.onCircleTapped.remove(_onPinTapped);
    super.dispose();
  }

  void moveTo(Basin basin) => _controller?.animateCamera(
    CameraUpdate.newLatLngZoom(LatLng(basin.latitude, basin.longitude), 9),
  );

  void _onPinTapped(Circle pin) {
    final basin = _basinOfPin[pin.id];
    if (basin != null) widget.onOpen(basin);
  }

  Future<void> _drawPins(List<Basin> basins) async {
    final controller = _controller;
    if (controller == null || !_styleLoaded || basins.isEmpty) return;

    await controller.clearCircles();
    _basinOfPin.clear();
    for (final basin in basins) {
      final pin = await controller.addCircle(
        CircleOptions(
          geometry: LatLng(basin.latitude, basin.longitude),
          circleRadius: 10,
          circleColor: _hex(AppColors.risk(basin.level)),
          circleOpacity: 0.85,
          circleStrokeColor: '#FFFFFF',
          circleStrokeWidth: 2,
        ),
      );
      _basinOfPin[pin.id] = basin;
    }
  }

  /// "#rrggbb", as the map wants its colours.
  static String _hex(Color color) =>
      '#${color.toARGB32().toRadixString(16).padLeft(8, '0').substring(2)}';

  @override
  Widget build(BuildContext context) {
    ref.listen(basinsStreamProvider, (_, basins) => basins.whenData(_drawPins));
    return MapLibreMap(
      styleString: _style,
      initialCameraPosition: _start,
      onMapCreated: (controller) {
        _controller = controller;
        controller.onCircleTapped.add(_onPinTapped);
      },
      onStyleLoadedCallback: () {
        _styleLoaded = true;
        _drawPins(ref.read(basinsStreamProvider).valueOrNull ?? const []);
      },
    );
  }
}
