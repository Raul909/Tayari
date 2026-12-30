import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:geolocator/geolocator.dart';
import 'package:image_picker/image_picker.dart';

import '../../models/report_status.dart';
import '../../providers/basin_provider.dart';
import '../../services/location_service.dart';
import '../shared/actions.dart';
import '../shared/spinner.dart';
import '../theme.dart';

/// The conditions someone can report, in the words of this form.
const _conditions = {
  ReportStatus.waterRising: 'Water rising rapidly',
  ReportStatus.roadFlooded: 'Road is flooded',
  ReportStatus.allClear: 'Water levels normal',
};

/// Reporting what a river is doing: a photo, where it was taken, and the
/// condition. Saved on the phone first, so it works without a signal.
class NewReportScreen extends ConsumerStatefulWidget {
  const NewReportScreen({super.key, required this.basinId});

  final String basinId;

  @override
  ConsumerState<NewReportScreen> createState() => _NewReportScreenState();
}

class _NewReportScreenState extends ConsumerState<NewReportScreen> {
  String? _photoPath;
  Position? _position;
  ReportStatus _status = ReportStatus.waterRising;
  bool _saving = false;

  Future<void> _addPhoto(ImageSource source) async {
    try {
      final photo = await ImagePicker().pickImage(source: source, maxWidth: 1600, imageQuality: 85);
      if (photo == null || !mounted) return;
      setState(() => _photoPath = photo.path);
      await _locate();
    } catch (error) {
      if (!mounted) return;
      showMessage(
        context,
        source == ImageSource.camera
            ? 'Could not open the camera. Try "Choose from gallery" instead.'
            : 'Could not open the gallery: $error',
      );
    }
  }

  /// The place goes with the photo. Without one the form says so on sending.
  Future<void> _locate() async {
    try {
      final position = await findPhone();
      if (mounted) setState(() => _position = position);
    } catch (_) {
      // Location is off or refused.
    }
  }

  Future<void> _save() async {
    final photoPath = _photoPath;
    final position = _position;
    if (photoPath == null || position == null) {
      showMessage(context, 'Take a photo and allow location access first.');
      return;
    }

    setState(() => _saving = true);
    try {
      final queue = await ref.read(reportQueueProvider.future);
      await queue.add(
        basinId: widget.basinId,
        status: _status,
        latitude: position.latitude,
        longitude: position.longitude,
        photoPath: photoPath,
      );
      queue.upload().ignore();
      if (!mounted) return;
      showMessage(context, 'Report saved. It will upload as soon as there is a connection.');
      Navigator.pop(context);
    } catch (error) {
      if (!mounted) return;
      setState(() => _saving = false);
      showMessage(context, 'Could not save the report: $error');
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Community report')),
    body: Padding(
      padding: const EdgeInsets.all(16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Expanded(
            child: _PhotoBox(path: _photoPath, onAdd: _addPhoto),
          ),
          const SizedBox(height: 12),
          _LocationLine(_position),
          const SizedBox(height: 16),
          DropdownButtonFormField<ReportStatus>(
            initialValue: _status,
            decoration: const InputDecoration(labelText: 'Current condition'),
            items: [
              for (final condition in _conditions.entries)
                DropdownMenuItem(value: condition.key, child: Text(condition.value)),
            ],
            onChanged: (status) => _status = status ?? _status,
          ),
          const SizedBox(height: 24),
          ElevatedButton(
            onPressed: _saving ? null : _save,
            child: _saving ? const Spinner.onButton() : const Text('Save & sync report'),
          ),
        ],
      ),
    ),
  );
}

/// The photo with a button to retake it, or an invitation to take one.
class _PhotoBox extends StatelessWidget {
  const _PhotoBox({required this.path, required this.onAdd});

  final String? path;
  final ValueChanged<ImageSource> onAdd;

  @override
  Widget build(BuildContext context) {
    final path = this.path;
    return ClipRRect(
      borderRadius: BorderRadius.circular(12),
      child: path == null ? _invitation() : _photo(path),
    );
  }

  Widget _photo(String path) => Stack(
    fit: StackFit.expand,
    children: [
      Image.file(File(path), fit: BoxFit.cover),
      Positioned(
        right: 8,
        bottom: 8,
        child: ElevatedButton.icon(
          onPressed: () => onAdd(ImageSource.camera),
          icon: const Icon(Icons.refresh, size: 16),
          label: const Text('Retake'),
        ),
      ),
    ],
  );

  Widget _invitation() => Container(
    decoration: BoxDecoration(
      color: AppColors.surfaceSunken,
      border: Border.all(color: AppColors.border),
      borderRadius: BorderRadius.circular(12),
    ),
    child: Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          IconButton(
            icon: const Icon(Icons.camera_alt_outlined, size: 56),
            color: AppColors.accent,
            tooltip: 'Take a photo',
            onPressed: () => onAdd(ImageSource.camera),
          ),
          const Text(
            'Take a photo of the conditions',
            style: TextStyle(color: AppColors.textMuted),
          ),
          TextButton(
            onPressed: () => onAdd(ImageSource.gallery),
            child: const Text('or choose from gallery'),
          ),
        ],
      ),
    ),
  );
}

class _LocationLine extends StatelessWidget {
  const _LocationLine(this.position);

  final Position? position;

  @override
  Widget build(BuildContext context) {
    final position = this.position;
    final color = position == null ? AppColors.textMuted : AppColors.riskLow;
    return Row(
      children: [
        Icon(
          position == null ? Icons.location_searching : Icons.location_on,
          size: 18,
          color: color,
        ),
        const SizedBox(width: 6),
        Expanded(
          child: Text(
            position == null
                ? 'Location will be captured with the photo'
                : 'Location: ${position.latitude.toStringAsFixed(4)}, '
                      '${position.longitude.toStringAsFixed(4)}',
            style: TextStyle(color: color, fontSize: 13),
          ),
        ),
      ],
    );
  }
}
