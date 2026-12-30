import 'package:flutter/material.dart';

/// Labels, icons and colours for the nine hazards, mirrored from the backend
/// registry (and the web app's `HAZARD_META`) so the first frame has them
/// without a request.
///
/// Icons are Material icons, the same family the web app draws, so a hazard
/// looks the same on both. Material has no earthquake glyph in Flutter's
/// built-in set, so that one is drawn by [HazardIcon] instead — `icon` is null
/// for it.
class HazardMeta {
  const HazardMeta(this.label, this.short, this.icon, this.color);

  final String label;

  /// One word, for buttons and lists.
  final String short;
  final IconData? icon;
  final Color color;
}

const kHazardMeta = <String, HazardMeta>{
  'flood': HazardMeta('River flooding', 'Flood', Icons.flood_outlined, Color(0xFF2E6F8E)),
  'earthquake': HazardMeta('Earthquake', 'Quake', null, Color(0xFF8A5A2B)),
  'tsunami': HazardMeta('Tsunami', 'Tsunami', Icons.tsunami_outlined, Color(0xFF1F5F73)),
  'volcano': HazardMeta('Volcanic activity', 'Volcano', Icons.volcano_outlined, Color(0xFFA2412A)),
  'cyclone': HazardMeta(
    'Cyclone & severe storm',
    'Storm',
    Icons.cyclone_outlined,
    Color(0xFF4C5B8C),
  ),
  'extreme_heat': HazardMeta('Extreme heat', 'Heat', Icons.thermostat_outlined, Color(0xFFC2603A)),
  'wildfire': HazardMeta(
    'Wildfire weather',
    'Wildfire',
    Icons.local_fire_department_outlined,
    Color(0xFFB4501F),
  ),
  'drought': HazardMeta('Drought', 'Drought', Icons.wb_sunny_outlined, Color(0xFF9A7B3F)),
  'landslide': HazardMeta('Landslide', 'Landslide', Icons.landslide_outlined, Color(0xFF6B5B45)),
};

HazardMeta hazardMeta(String hazard) =>
    kHazardMeta[hazard] ??
    HazardMeta(hazard, hazard, Icons.warning_amber_outlined, const Color(0xFF6B6558));

/// How fast a hazard arrives, in words someone can act on.
const kOnsetLabels = <String, String>{
  'instant': 'No warning possible',
  'minutes': 'Minutes',
  'hours': 'Hours',
  'days': 'Days',
  'seasons': 'Weeks to months',
};
