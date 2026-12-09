import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';

import 'app_theme_colors.dart';

/// Typography tokens mapped from the Figma MultiAI design system.
///
/// Headings & display titles use **Plus Jakarta Sans** (`header-*`, `text-xl/*`).
/// Body copy, labels, and UI controls use **DM Sans** (`paragraph-*`, `text-lg/md/sm`).
abstract class AppThemeTextStyles {
  AppThemeTextStyles._();

  // ── Exact Figma Text Style Scale ──────────────────────────────────────────

  /// Figma `header-md/semi bold`: Plus Jakarta Sans SemiBold 36/44, -2% tracking.
  static TextStyle headerMdSemiBold({Color? color}) =>
      GoogleFonts.plusJakartaSans(
        color: color,
        fontSize: 36,
        fontWeight: FontWeight.w600,
        height: 44 / 36,
        letterSpacing: -0.72,
      );

  /// Figma `header-sm/bold`: Plus Jakarta Sans Bold 30/38.
  static TextStyle headerSmBold({Color? color}) => GoogleFonts.plusJakartaSans(
    color: color,
    fontSize: 30,
    fontWeight: FontWeight.w700,
    height: 38 / 30,
  );

  /// Figma `header-sm/semi bold`: Plus Jakarta Sans SemiBold 30/38.
  static TextStyle headerSmSemiBold({Color? color}) =>
      GoogleFonts.plusJakartaSans(
        color: color,
        fontSize: 30,
        fontWeight: FontWeight.w600,
        height: 38 / 30,
      );

  /// Figma `header-xs/semi bold`: Plus Jakarta Sans SemiBold 24/32.
  static TextStyle headerXsSemiBold({Color? color}) =>
      GoogleFonts.plusJakartaSans(
        color: color,
        fontSize: 24,
        fontWeight: FontWeight.w600,
        height: 32 / 24,
      );

  /// Figma `text-xl/bold`: Plus Jakarta Sans Bold 20/30.
  static TextStyle textXlBold({Color? color}) => GoogleFonts.plusJakartaSans(
    color: color,
    fontSize: 20,
    fontWeight: FontWeight.w700,
    height: 30 / 20,
  );

  /// Figma `text-xl/semi bold`: Plus Jakarta Sans SemiBold 20/30.
  static TextStyle textXlSemiBold({Color? color}) =>
      GoogleFonts.plusJakartaSans(
        color: color,
        fontSize: 20,
        fontWeight: FontWeight.w600,
        height: 30 / 20,
      );

  /// Figma `paragraph-xl/semi bold`: DM Sans SemiBold 20/30.
  static TextStyle paragraphXlSemiBold({Color? color}) => GoogleFonts.dmSans(
    color: color,
    fontSize: 20,
    fontWeight: FontWeight.w600,
    height: 30 / 20,
  );

  /// Figma `paragraph-xl/medium`: DM Sans Medium 20/30.
  static TextStyle paragraphXlMedium({Color? color}) => GoogleFonts.dmSans(
    color: color,
    fontSize: 20,
    fontWeight: FontWeight.w500,
    height: 30 / 20,
  );

  /// Figma `text-lg/bold`: DM Sans Bold 18/28.
  static TextStyle textLgBold({Color? color}) => GoogleFonts.dmSans(
    color: color,
    fontSize: 18,
    fontWeight: FontWeight.w700,
    height: 28 / 18,
  );

  /// Figma `paragraph-lg/semi bold`: DM Sans SemiBold 18/28.
  static TextStyle paragraphLgSemiBold({Color? color}) => GoogleFonts.dmSans(
    color: color,
    fontSize: 18,
    fontWeight: FontWeight.w600,
    height: 28 / 18,
  );

  /// Figma `paragraph-lg/medium`: DM Sans Medium 18/28.
  static TextStyle paragraphLgMedium({Color? color}) => GoogleFonts.dmSans(
    color: color,
    fontSize: 18,
    fontWeight: FontWeight.w500,
    height: 28 / 18,
  );

  /// Figma `paragraph-lg/regular`: DM Sans Regular 18/28.
  static TextStyle paragraphLgRegular({Color? color}) => GoogleFonts.dmSans(
    color: color,
    fontSize: 18,
    fontWeight: FontWeight.w400,
    height: 28 / 18,
  );

  /// Figma `paragraph-md/semi bold` / `text-md/semi bold`: DM Sans SemiBold 16/24.
  static TextStyle paragraphMdSemiBold({Color? color}) => GoogleFonts.dmSans(
    color: color,
    fontSize: 16,
    fontWeight: FontWeight.w600,
    height: 24 / 16,
  );

  /// Figma `paragraph-md/medium`: DM Sans Medium 16/24.
  static TextStyle paragraphMdMedium({Color? color}) => GoogleFonts.dmSans(
    color: color,
    fontSize: 16,
    fontWeight: FontWeight.w500,
    height: 24 / 16,
  );

  /// Figma `paragraph-md/regular` / `text-md/regular`: DM Sans Regular 16/24.
  static TextStyle paragraphMdRegular({Color? color}) => GoogleFonts.dmSans(
    color: color,
    fontSize: 16,
    fontWeight: FontWeight.w400,
    height: 24 / 16,
  );

  /// Figma `paragraph-sm/semi bold`: DM Sans SemiBold 14/20.
  static TextStyle paragraphSmSemiBold({Color? color}) => GoogleFonts.dmSans(
    color: color,
    fontSize: 14,
    fontWeight: FontWeight.w600,
    height: 20 / 14,
  );

  /// Figma `paragraph-sm/medium` / `text-sm/medium`: DM Sans Medium 14/20.
  static TextStyle paragraphSmMedium({Color? color}) => GoogleFonts.dmSans(
    color: color,
    fontSize: 14,
    fontWeight: FontWeight.w500,
    height: 20 / 14,
  );

  /// Figma `paragraph-sm/regular` / `text-sm/regular`: DM Sans Regular 14/20.
  static TextStyle paragraphSmRegular({Color? color}) => GoogleFonts.dmSans(
    color: color,
    fontSize: 14,
    fontWeight: FontWeight.w400,
    height: 20 / 14,
  );

  /// Figma `paragraph-xs/regular`: DM Sans Regular 12/18.
  static TextStyle paragraphXsRegular({Color? color}) => GoogleFonts.dmSans(
    color: color,
    fontSize: 12,
    fontWeight: FontWeight.w400,
    height: 18 / 12,
  );

  // ── Backward-compatible component text style getters ──────────────────────

  static TextStyle get appBarTitleStyle =>
      textXlBold(color: AppThemeColors.primaryText);

  static TextStyle get buttonTextStyle => GoogleFonts.dmSans(
    fontSize: 16,
    fontWeight: FontWeight.w600,
    height: 24 / 16,
  );

  static TextStyle get inputHintStyle =>
      paragraphMdRegular(color: AppThemeColors.hintText);

  static TextStyle get inputLabelStyle =>
      paragraphMdMedium(color: AppThemeColors.primaryText);

  static TextStyle get splashLargeText =>
      headerMdSemiBold(color: AppThemeColors.primaryText);

  static TextStyle get splashMediumText =>
      paragraphLgRegular(color: AppThemeColors.subtitleText);

  static TextStyle get onboardingLargeText =>
      headerSmSemiBold(color: AppThemeColors.primaryText);

  static TextStyle get onboardingMediumText =>
      paragraphLgRegular(color: AppThemeColors.subtitleText);

  // ── Unified Material TextTheme factory (shared by Light & Dark themes) ────

  static TextTheme textTheme({
    required Color primary,
    required Color secondary,
    required Color hint,
    Color? displayColor,
  }) {
    final headingColor = displayColor ?? primary;
    return TextTheme(
      displayLarge: headerMdSemiBold(color: headingColor),
      displayMedium: headerSmBold(color: headingColor),
      displaySmall: headerSmSemiBold(color: headingColor),
      headlineLarge: headerXsSemiBold(color: headingColor),
      headlineMedium: textXlBold(color: primary),
      headlineSmall: textLgBold(color: primary),
      titleLarge: paragraphXlSemiBold(color: primary),
      titleMedium: paragraphLgSemiBold(color: primary),
      titleSmall: paragraphMdSemiBold(color: primary),
      bodyLarge: paragraphLgRegular(color: primary),
      bodyMedium: paragraphMdRegular(color: primary),
      bodySmall: paragraphSmRegular(color: secondary),
      labelLarge: paragraphMdMedium(color: primary),
      labelMedium: paragraphSmMedium(color: secondary),
      labelSmall: paragraphXsRegular(color: hint),
    );
  }
}
