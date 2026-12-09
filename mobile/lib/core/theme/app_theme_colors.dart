import 'package:flutter/material.dart';

/// Centralized dark-mode color palette mapped from the Figma MultiAI design
/// system (`Primary` collection — Dark Mode).
abstract class AppThemeColors {
  AppThemeColors._();

  // Brand & accent tokens (Figma Dark Mode: Primary = Blue Primary/300).
  static const Color brandBlue = Color(0xFF0006B1);
  static const Color primaryAccent = Color(0xFFD9DDFF);
  static const Color onPrimary = Color(0xFF000350);
  static const Color secondary = Color(0xFF262626);
  static const Color secondaryForeground = Color(0xFFFAFAFA);
  static const Color secondaryAccent = Color(0xFF000585);
  static const Color accent = Color(0xFF0092B8);
  static const Color accentSurface = Color(0xFF0A0A0A);
  static const Color accentForeground = Color(0xFFFAFAFA);
  static const Color ring = Color(0xFFD9DDFF);

  // Neutral ink ramp (Figma Dark Mode primitives). Lower numbers are deeper.
  static const Color neutral950 = Color(0xFF050507);
  static const Color neutral900 = Color(0xFF0A0A0A);
  static const Color neutral850 = Color(0xFF121214);
  static const Color neutral800 = Color(0xFF171717);
  static const Color neutral700 = Color(0xFF262626);
  static const Color neutral600 = Color(0xFF343434);
  static const Color neutral500 = Color(0xFF454749);
  static const Color neutral400 = Color(0xFF676767);
  static const Color neutral300 = Color(0xFFA1A1A1);
  static const Color neutral200 = Color(0xFFC4C6D4);
  static const Color neutral100 = Color(0xFFE6E9FF);
  static const Color neutral0 = Color(0xFFFAFAFA);

  // Surfaces and backgrounds.
  static const Color background = neutral900;
  static const Color surface = neutral800;
  static const Color surfaceHigh = neutral700;
  static const Color card = neutral800;
  static const Color cardForeground = neutral0;
  static const Color sidebarBackground = neutral800;
  static const Color muted = neutral700;
  static const Color mutedForeground = neutral300;
  static const Color onboardingBackground = neutral900;
  static const Color splashBackground = neutral900;
  static const Color readingBackground = neutral900;
  static const Color homeGradientStart = Color(0xFF171724);
  static const Color homeGradientEnd = neutral900;

  // Event cards.
  static const Color activeCardBackground = neutral800;
  static const Color activeCardBorder = neutral700;
  static const Color archivedCardBackground = neutral850;
  static const Color archivedCardBorder = neutral700;
  static const Color cardDateText = neutral300;
  static const Color archivedTitle = neutral300;
  static const Color archivedDate = neutral400;

  static const double activeCardBackgroundOpacity = 0.4;
  static const double archivedCardBackgroundOpacity = 0.1;
  static const double archivedCardBorderOpacity = 0.4;

  // Text colors.
  static const Color primaryText = neutral0;
  static const Color secondaryText = neutral300;
  static const Color hintText = neutral400;
  static const Color subtitleText = neutral300;

  // Brand accent moments & Figma paint styles (`gr`, `gr2`).
  static const Color dividerText = neutral300;
  static const Color divider = neutral700;
  static const Color gradientOverlay = Color(0x330006B1);

  // Gradient stops from Figma paint styles `gr` and `gr2`.
  static const Color gradientAccentStart = Color(0xFF00C2FF);
  static const Color gradientAccentMid = Color(0xFF373FFF);
  static const Color gradientAccentEnd = Color(0xFF8F00FF);
  static const Color warmGradientStart = Color(0xFFFE5C1C);
  static const Color warmGradientEnd = Color(0xFFF5B85B);

  // Scrim for image-behind-text & modal backdrops.
  static const Color scrim = Color(0xCC0A0A0A);
  static const Color modalScrim = Color(0x990A0A0A);

  // Interactive elements.
  static const Color button = primaryAccent;
  static const Color selected = Color(0x26D9DDFF);
  static const Color border = neutral700;
  static const Color inputFill = neutral600;
  static const Color inputBorder = neutral700;
  static const Color formCard = Color(0x1AD9DDFF);

  // Status colors (Figma: Green/300, Red/200, Green/50, Red/50).
  static const Color success = Color(0xFF22C55E);
  static const Color successTint = Color(0xFF143523);
  static const Color successForeground = Color(0xFFE6F9EE);
  static const Color error = Color(0xFFE7000B);
  static const Color destructiveSolid = Color(0xFFDC2626);
  static const Color errorTint = Color(0xFF3A1215);
  static const Color errorForeground = Color(0xFFFFEDEE);
  static const Color warning = Color(0xFFF5B85B);
  static const Color info = accent;
  static const Color activeEventDot = success;

  // Utility colors.
  static const Color highlight = accent;
  static const Color bookmark = primaryAccent;
  static const Color google = Color(0xFF4285F4);
  static const Color apple = Color(0xFFFFFFFF);
  static const Color overlay = Color(0x99000000);
  static const Color shimmer = neutral700;
  static const Color photoSlot = neutral600;
  static const Color tipsBackground = Color(0x14FFFFFF);
  static const Color enrollDisabled = Color(0x33262626);

  // Elevation shadows.
  static const Color shadowSoft = Color(0x40000000);
  static const Color shadowMedium = Color(0x59000000);

  // Tabs.
  static const Color tabUnselectedText = neutral300;
  static const Color tabDivider = Color.fromRGBO(255, 255, 255, 0.08);
}
