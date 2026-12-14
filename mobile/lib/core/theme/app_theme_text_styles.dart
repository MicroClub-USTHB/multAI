import 'package:flutter/material.dart';

import '../design/tokens.dart';
import 'app_theme_colors.dart';

/// Typography tokens mapped from the Figma MultiAI design system.
///
/// Uses the bundled offline `PlusJakartaSans` (headings) and `DMSans` (body/UI)
/// font families via [MText] so tests and runtime never fetch Google Fonts.
abstract class AppThemeTextStyles {
  AppThemeTextStyles._();

  static TextStyle headerMdSemiBold({Color? color}) =>
      MText.hMdSemibold.copyWith(color: color);

  static TextStyle headerSmBold({Color? color}) =>
      MText.hSmBold.copyWith(color: color);

  static TextStyle headerSmSemiBold({Color? color}) =>
      MText.hSmSemibold.copyWith(color: color);

  static TextStyle headerXsSemiBold({Color? color}) =>
      MText.hXsSemibold.copyWith(color: color);

  static TextStyle textXlBold({Color? color}) =>
      MText.jakarta(20, 30, FontWeight.w700).copyWith(color: color);

  static TextStyle textXlSemiBold({Color? color}) =>
      MText.jakarta(20, 30, FontWeight.w600).copyWith(color: color);

  static TextStyle paragraphXlSemiBold({Color? color}) =>
      MText.xlSemibold.copyWith(color: color);

  static TextStyle paragraphXlMedium({Color? color}) =>
      MText.xlMedium.copyWith(color: color);

  static TextStyle textLgBold({Color? color}) =>
      MText.lgSemibold.copyWith(fontWeight: FontWeight.w700, color: color);

  static TextStyle paragraphLgSemiBold({Color? color}) =>
      MText.lgSemibold.copyWith(color: color);

  static TextStyle paragraphLgMedium({Color? color}) =>
      MText.lgMedium.copyWith(color: color);

  static TextStyle paragraphLgRegular({Color? color}) =>
      MText.lg.copyWith(color: color);

  static TextStyle paragraphMdSemiBold({Color? color}) =>
      MText.mdSemibold.copyWith(color: color);

  static TextStyle paragraphMdMedium({Color? color}) =>
      MText.mdMedium.copyWith(color: color);

  static TextStyle paragraphMdRegular({Color? color}) =>
      MText.md.copyWith(color: color);

  static TextStyle paragraphSmSemiBold({Color? color}) =>
      MText.smSemibold.copyWith(color: color);

  static TextStyle paragraphSmMedium({Color? color}) =>
      MText.smMedium.copyWith(color: color);

  static TextStyle paragraphSmRegular({Color? color}) =>
      MText.sm.copyWith(color: color);

  static TextStyle paragraphXsRegular({Color? color}) =>
      MText.xs.copyWith(color: color);

  // ── Backward-compatible component text style getters ──────────────────────

  static TextStyle get appBarTitleStyle =>
      textXlBold(color: AppThemeColors.primaryText);

  static TextStyle get buttonTextStyle => MText.mdSemibold;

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
