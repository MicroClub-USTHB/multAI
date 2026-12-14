import 'package:flutter/material.dart';

/// Light-mode color palette mapped directly from the Figma MultiAI design
/// system (`Primary` collection — Light Mode).
abstract class AppThemeColorsLight {
  AppThemeColorsLight._();

  // Brand & accent tokens (Figma Light Mode: Primary = Baby Blue/800).
  static const Color brandBlue = Color(0xFF0006B1);
  static const Color primaryAccent = Color(0xFF0006B1);
  static const Color onPrimary = Color(0xFFFFFFFF);
  static const Color secondary = Color(0xFFE6E9FF);
  static const Color secondaryForeground = Color(0xFF000585);
  static const Color secondaryAccent = Color(0xFF000585);
  static const Color accent = Color(0xFF0092B8);
  static const Color accentSurface = Color(0xFFECFEFF);
  static const Color accentForeground = Color(0xFF0092B8);
  static const Color ring = Color(0xFFD9DDFF);

  // Neutral & blue-tinted ramp (Figma Light Mode primitives).
  static const Color neutral0 = Color(0xFF000350); // Baby Blue/1000 (Foreground)
  static const Color neutral100 = Color(0xFF1E1B4B); // Blue Primary/500 (Card FG)
  static const Color neutral200 = Color(0xFF000585); // Baby Blue/900
  static const Color neutral300 = Color(0xFF54588B); // Blue Primary/400 (Muted FG)
  static const Color neutral400 = Color(0xFF676767); // Gray/300
  static const Color neutral500 = Color(0xFFD9DDFF); // Blue Primary/300 (Ring)
  static const Color neutral600 = Color(0xFFE6E9FF); // Blue Primary/200 (Border)
  static const Color neutral700 = Color(0xFFE6E9FF); // Blue Primary/200 (Divider)
  static const Color neutral800 = Color(0xFFF0F0F3); // Baby Blue/50
  static const Color neutral850 = Color(0xFFF9FAFF); // Blue Primary/100 (Input/Muted/Drawer)
  static const Color neutral900 = Color(0xFFFAFAFA); // Blue Primary/50
  static const Color neutral950 = Color(0xFFFFFFFF); // Neutral/White (Background/Card)

  // Surfaces and backgrounds.
  static const Color background = neutral950;
  static const Color surface = neutral950;
  static const Color surfaceHigh = neutral850;
  static const Color card = neutral950;
  static const Color cardForeground = neutral100;
  static const Color sidebarBackground = neutral850;
  static const Color muted = neutral850;
  static const Color mutedForeground = neutral300;
  static const Color homeGradientStart = Color(0xFFE6E9FF);
  static const Color homeGradientEnd = Color(0xFFFAFAFA);

  // Text colors.
  static const Color primaryText = neutral0;
  static const Color secondaryText = neutral300;
  static const Color hintText = neutral300;
  static const Color subtitleText = neutral300;

  // UI elements.
  static const Color divider = neutral700;
  static const Color inputFill = neutral850;
  static const Color inputBorder = neutral600;
  static const Color border = neutral600;
  static const Color selected = accentSurface;
  static const Color modalScrim = Color(0x66171447); // #171447 @ 40%

  // Status colors (Figma: Green/300, Green/50, Red/200, Red/50).
  static const Color success = Color(0xFF22C55E);
  static const Color successTint = Color(0xFFE6F9EE);
  static const Color error = Color(0xFFE7000B);
  static const Color destructiveSolid = Color(0xFFDC2626);
  static const Color errorTint = Color(0xFFFFEDEE);
  static const Color warning = Color(0xFFF5B85B);
  static const Color info = accent;

  // Interactive elements.
  static const Color button = primaryAccent;

  // Shadows (Figma: Shadow/xs #0A0D12@5%, Shadow/shadow-md #000000@10%).
  static const Color shadowSoft = Color(0x0D0A0D12);
  static const Color shadowMedium = Color(0x1A000000);
  static const Color tabUnselectedText = neutral300;
}
