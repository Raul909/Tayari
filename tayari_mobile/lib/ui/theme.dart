import 'package:flutter/material.dart';

/// Tayari palette. Mirrors the web app's tokens (frontend globals.css): plain
/// neutrals, one blue for things you can press, and the warning scale as the
/// only other colour.
class AppColors {
  static const paper = Color(0xFFF4F4F2);
  static const bgSecondary = Color(0xFFECECE9);
  static const surface = Color(0xFFFFFFFF);
  static const surfaceSunken = Color(0xFFF7F7F5);

  static const textPrimary = Color(0xFF17191C);
  static const textSecondary = Color(0xFF474B52);
  // 5.6:1 on white: readable outdoors on a dim screen.
  static const textMuted = Color(0xFF61666E);

  static const accent = Color(0xFF1A56A6);

  static const border = Color(0xFFDFE0E2);
  static const borderStrong = Color(0xFFC3C6CB);

  static const riskLow = Color(0xFF4F7A57);
  static const riskModerate = Color(0xFFC99700);
  static const riskHigh = Color(0xFFD4570F);
  static const riskExtreme = Color(0xFFB0182A);

  /// Risk colour for *text*: darker shades that stay readable on white and on
  /// the pale tints.
  static Color riskText(String? level) {
    switch ((level ?? '').toUpperCase()) {
      case 'EXTREME':
        return const Color(0xFF9A1022);
      case 'HIGH':
        return const Color(0xFFA8400A);
      case 'MODERATE':
        return const Color(0xFF7A5C00);
      default:
        return const Color(0xFF3C6344);
    }
  }

  /// Map a backend risk level string to its colour.
  static Color risk(String? level) {
    switch ((level ?? '').toUpperCase()) {
      case 'EXTREME':
        return riskExtreme;
      case 'HIGH':
        return riskHigh;
      case 'MODERATE':
        return riskModerate;
      default:
        return riskLow;
    }
  }
}

/// Font families: the platform's own sans-serif throughout (no bundled fonts,
/// so the APK stays small), as on the web.
class AppFonts {
  static const mono = 'monospace';
}

ThemeData buildTayariTheme() {
  final base = ThemeData(
    useMaterial3: true,
    brightness: Brightness.light,
  );

  return base.copyWith(
    scaffoldBackgroundColor: AppColors.paper,
    colorScheme: base.colorScheme.copyWith(
      primary: AppColors.accent,
      secondary: AppColors.accent,
      surface: AppColors.surface,
      onSurface: AppColors.textPrimary,
    ),
    appBarTheme: const AppBarTheme(
      backgroundColor: AppColors.paper,
      foregroundColor: AppColors.textPrimary,
      elevation: 0,
      scrolledUnderElevation: 0.5,
      centerTitle: false,
      titleTextStyle: TextStyle(
        color: AppColors.textPrimary,
        fontSize: 20,
        fontWeight: FontWeight.w600,
      ),
    ),
    textTheme: base.textTheme.apply(
      bodyColor: AppColors.textPrimary,
      displayColor: AppColors.textPrimary,
    ),
    dividerColor: AppColors.border,
    iconTheme: const IconThemeData(color: AppColors.textSecondary),
    elevatedButtonTheme: ElevatedButtonThemeData(
      style: ElevatedButton.styleFrom(
        backgroundColor: AppColors.accent,
        foregroundColor: Colors.white,
        elevation: 0,
        padding: const EdgeInsets.symmetric(vertical: 14, horizontal: 20),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(4)),
        textStyle: const TextStyle(fontSize: 15, fontWeight: FontWeight.w600),
      ),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: AppColors.surface,
      border: OutlineInputBorder(
        borderRadius: BorderRadius.circular(4),
        borderSide: const BorderSide(color: AppColors.borderStrong),
      ),
      enabledBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(4),
        borderSide: const BorderSide(color: AppColors.borderStrong),
      ),
      focusedBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(4),
        borderSide: const BorderSide(color: AppColors.accent, width: 1.5),
      ),
      labelStyle: const TextStyle(color: AppColors.textSecondary),
    ),
    snackBarTheme: const SnackBarThemeData(
      behavior: SnackBarBehavior.floating,
      backgroundColor: AppColors.textPrimary,
      contentTextStyle: TextStyle(color: AppColors.paper),
    ),
  );
}
