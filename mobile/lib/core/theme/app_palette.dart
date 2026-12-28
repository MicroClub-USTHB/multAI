import 'package:flutter/material.dart';

import 'app_theme_colors.dart';
import 'app_theme_colors_light.dart';

/// A complete, mode-aware color palette.
///
/// Screens should read colors from [AppPalette] through the `context.colors`
/// extension instead of referencing [AppThemeColors] or [AppThemeColorsLight]
/// directly so every widget repaints correctly when switching themes.
@immutable
class AppPalette {
  const AppPalette({
    required this.brandBlue,
    required this.primaryAccent,
    required this.onPrimary,
    required this.secondary,
    required this.secondaryForeground,
    required this.secondaryAccent,
    required this.accent,
    required this.accentSurface,
    required this.accentForeground,
    required this.ring,
    required this.neutral0,
    required this.neutral100,
    required this.neutral200,
    required this.neutral300,
    required this.neutral400,
    required this.neutral500,
    required this.neutral600,
    required this.neutral700,
    required this.neutral800,
    required this.neutral850,
    required this.neutral900,
    required this.neutral950,
    required this.background,
    required this.surface,
    required this.surfaceHigh,
    required this.card,
    required this.cardForeground,
    required this.sidebarBackground,
    required this.muted,
    required this.mutedForeground,
    required this.onboardingBackground,
    required this.splashBackground,
    required this.readingBackground,
    required this.homeGradientStart,
    required this.homeGradientEnd,
    required this.activeCardBackground,
    required this.activeCardBorder,
    required this.archivedCardBackground,
    required this.archivedCardBorder,
    required this.cardDateText,
    required this.archivedTitle,
    required this.archivedDate,
    required this.primaryText,
    required this.secondaryText,
    required this.hintText,
    required this.subtitleText,
    required this.dividerText,
    required this.divider,
    required this.gradientOverlay,
    required this.gradientAccentStart,
    required this.gradientAccentEnd,
    required this.scrim,
    required this.modalScrim,
    required this.button,
    required this.selected,
    required this.border,
    required this.inputFill,
    required this.inputBorder,
    required this.formCard,
    required this.success,
    required this.successTint,
    required this.error,
    required this.errorTint,
    required this.destructiveSolid,
    required this.warning,
    required this.info,
    required this.activeEventDot,
    required this.highlight,
    required this.bookmark,
    required this.google,
    required this.apple,
    required this.overlay,
    required this.shimmer,
    required this.photoSlot,
    required this.tipsBackground,
    required this.enrollDisabled,
    required this.shadowSoft,
    required this.shadowMedium,
    required this.tabUnselectedText,
    required this.tabDivider,
  });

  final Color brandBlue;
  final Color primaryAccent;
  final Color onPrimary;
  final Color secondary;
  final Color secondaryForeground;
  final Color secondaryAccent;
  final Color accent;
  final Color accentSurface;
  final Color accentForeground;
  final Color ring;

  final Color neutral0;
  final Color neutral100;
  final Color neutral200;
  final Color neutral300;
  final Color neutral400;
  final Color neutral500;
  final Color neutral600;
  final Color neutral700;
  final Color neutral800;
  final Color neutral850;
  final Color neutral900;
  final Color neutral950;

  final Color background;
  final Color surface;
  final Color surfaceHigh;
  final Color card;
  final Color cardForeground;
  final Color sidebarBackground;
  final Color muted;
  final Color mutedForeground;
  final Color onboardingBackground;
  final Color splashBackground;
  final Color readingBackground;
  final Color homeGradientStart;
  final Color homeGradientEnd;
  final Color activeCardBackground;
  final Color activeCardBorder;
  final Color archivedCardBackground;
  final Color archivedCardBorder;
  final Color cardDateText;
  final Color archivedTitle;
  final Color archivedDate;

  final Color primaryText;
  final Color secondaryText;
  final Color hintText;
  final Color subtitleText;

  final Color dividerText;
  final Color divider;
  final Color gradientOverlay;
  final Color gradientAccentStart;
  final Color gradientAccentEnd;
  final Color scrim;
  final Color modalScrim;

  final Color button;
  final Color selected;
  final Color border;
  final Color inputFill;
  final Color inputBorder;
  final Color formCard;

  final Color success;
  final Color successTint;
  final Color error;
  final Color errorTint;
  final Color destructiveSolid;
  final Color warning;
  final Color info;
  final Color activeEventDot;

  final Color highlight;
  final Color bookmark;
  final Color google;
  final Color apple;
  final Color overlay;
  final Color shimmer;
  final Color photoSlot;
  final Color tipsBackground;
  final Color enrollDisabled;

  final Color shadowSoft;
  final Color shadowMedium;
  final Color tabUnselectedText;
  final Color tabDivider;

  /// Dark-mode palette from the Figma `Primary` collection (Dark Mode).
  static const AppPalette dark = AppPalette(
    brandBlue: AppThemeColors.brandBlue,
    primaryAccent: AppThemeColors.primaryAccent,
    onPrimary: AppThemeColors.onPrimary,
    secondary: AppThemeColors.secondary,
    secondaryForeground: AppThemeColors.secondaryForeground,
    secondaryAccent: AppThemeColors.secondaryAccent,
    accent: AppThemeColors.accent,
    accentSurface: AppThemeColors.accentSurface,
    accentForeground: AppThemeColors.accentForeground,
    ring: AppThemeColors.ring,
    neutral0: AppThemeColors.neutral0,
    neutral100: AppThemeColors.neutral100,
    neutral200: AppThemeColors.neutral200,
    neutral300: AppThemeColors.neutral300,
    neutral400: AppThemeColors.neutral400,
    neutral500: AppThemeColors.neutral500,
    neutral600: AppThemeColors.neutral600,
    neutral700: AppThemeColors.neutral700,
    neutral800: AppThemeColors.neutral800,
    neutral850: AppThemeColors.neutral850,
    neutral900: AppThemeColors.neutral900,
    neutral950: AppThemeColors.neutral950,
    background: AppThemeColors.background,
    surface: AppThemeColors.surface,
    surfaceHigh: AppThemeColors.surfaceHigh,
    card: AppThemeColors.card,
    cardForeground: AppThemeColors.cardForeground,
    sidebarBackground: AppThemeColors.sidebarBackground,
    muted: AppThemeColors.muted,
    mutedForeground: AppThemeColors.mutedForeground,
    onboardingBackground: AppThemeColors.onboardingBackground,
    splashBackground: AppThemeColors.splashBackground,
    readingBackground: AppThemeColors.readingBackground,
    homeGradientStart: AppThemeColors.homeGradientStart,
    homeGradientEnd: AppThemeColors.homeGradientEnd,
    activeCardBackground: AppThemeColors.activeCardBackground,
    activeCardBorder: AppThemeColors.activeCardBorder,
    archivedCardBackground: AppThemeColors.archivedCardBackground,
    archivedCardBorder: AppThemeColors.archivedCardBorder,
    cardDateText: AppThemeColors.cardDateText,
    archivedTitle: AppThemeColors.archivedTitle,
    archivedDate: AppThemeColors.archivedDate,
    primaryText: AppThemeColors.primaryText,
    secondaryText: AppThemeColors.secondaryText,
    hintText: AppThemeColors.hintText,
    subtitleText: AppThemeColors.subtitleText,
    dividerText: AppThemeColors.dividerText,
    divider: AppThemeColors.divider,
    gradientOverlay: AppThemeColors.gradientOverlay,
    gradientAccentStart: AppThemeColors.gradientAccentStart,
    gradientAccentEnd: AppThemeColors.gradientAccentEnd,
    scrim: AppThemeColors.scrim,
    modalScrim: AppThemeColors.modalScrim,
    button: AppThemeColors.button,
    selected: AppThemeColors.selected,
    border: AppThemeColors.border,
    inputFill: AppThemeColors.inputFill,
    inputBorder: AppThemeColors.inputBorder,
    formCard: AppThemeColors.formCard,
    success: AppThemeColors.success,
    successTint: AppThemeColors.successTint,
    error: AppThemeColors.error,
    errorTint: AppThemeColors.errorTint,
    destructiveSolid: AppThemeColors.destructiveSolid,
    warning: AppThemeColors.warning,
    info: AppThemeColors.info,
    activeEventDot: AppThemeColors.activeEventDot,
    highlight: AppThemeColors.highlight,
    bookmark: AppThemeColors.bookmark,
    google: AppThemeColors.google,
    apple: AppThemeColors.apple,
    overlay: AppThemeColors.overlay,
    shimmer: AppThemeColors.shimmer,
    photoSlot: AppThemeColors.photoSlot,
    tipsBackground: AppThemeColors.tipsBackground,
    enrollDisabled: AppThemeColors.enrollDisabled,
    shadowSoft: AppThemeColors.shadowSoft,
    shadowMedium: AppThemeColors.shadowMedium,
    tabUnselectedText: AppThemeColors.tabUnselectedText,
    tabDivider: AppThemeColors.tabDivider,
  );

  /// Light-mode palette from the Figma `Primary` collection (Light Mode).
  static const AppPalette light = AppPalette(
    brandBlue: AppThemeColorsLight.brandBlue,
    primaryAccent: AppThemeColorsLight.primaryAccent,
    onPrimary: AppThemeColorsLight.onPrimary,
    secondary: AppThemeColorsLight.secondary,
    secondaryForeground: AppThemeColorsLight.secondaryForeground,
    secondaryAccent: AppThemeColorsLight.secondaryAccent,
    accent: AppThemeColorsLight.accent,
    accentSurface: AppThemeColorsLight.accentSurface,
    accentForeground: AppThemeColorsLight.accentForeground,
    ring: AppThemeColorsLight.ring,
    neutral0: AppThemeColorsLight.neutral0,
    neutral100: AppThemeColorsLight.neutral100,
    neutral200: AppThemeColorsLight.neutral200,
    neutral300: AppThemeColorsLight.neutral300,
    neutral400: AppThemeColorsLight.neutral400,
    neutral500: AppThemeColorsLight.neutral500,
    neutral600: AppThemeColorsLight.neutral600,
    neutral700: AppThemeColorsLight.neutral700,
    neutral800: AppThemeColorsLight.neutral800,
    neutral850: AppThemeColorsLight.neutral850,
    neutral900: AppThemeColorsLight.neutral900,
    neutral950: AppThemeColorsLight.neutral950,
    background: AppThemeColorsLight.background,
    surface: AppThemeColorsLight.surface,
    surfaceHigh: AppThemeColorsLight.surfaceHigh,
    card: AppThemeColorsLight.card,
    cardForeground: AppThemeColorsLight.cardForeground,
    sidebarBackground: AppThemeColorsLight.sidebarBackground,
    muted: AppThemeColorsLight.muted,
    mutedForeground: AppThemeColorsLight.mutedForeground,
    onboardingBackground: AppThemeColorsLight.background,
    splashBackground: AppThemeColorsLight.background,
    readingBackground: AppThemeColorsLight.background,
    homeGradientStart: AppThemeColorsLight.homeGradientStart,
    homeGradientEnd: AppThemeColorsLight.homeGradientEnd,
    activeCardBackground: AppThemeColorsLight.card,
    activeCardBorder: AppThemeColorsLight.border,
    archivedCardBackground: AppThemeColorsLight.surfaceHigh,
    archivedCardBorder: AppThemeColorsLight.border,
    cardDateText: AppThemeColorsLight.mutedForeground,
    archivedTitle: AppThemeColorsLight.primaryText,
    archivedDate: AppThemeColorsLight.mutedForeground,
    primaryText: AppThemeColorsLight.primaryText,
    secondaryText: AppThemeColorsLight.secondaryText,
    hintText: AppThemeColorsLight.hintText,
    subtitleText: AppThemeColorsLight.subtitleText,
    dividerText: AppThemeColorsLight.mutedForeground,
    divider: AppThemeColorsLight.divider,
    gradientOverlay: AppThemeColors.gradientOverlay,
    gradientAccentStart: AppThemeColors.gradientAccentStart,
    gradientAccentEnd: AppThemeColors.gradientAccentEnd,
    scrim: AppThemeColorsLight.modalScrim,
    modalScrim: AppThemeColorsLight.modalScrim,
    button: AppThemeColorsLight.button,
    selected: AppThemeColorsLight.selected,
    border: AppThemeColorsLight.border,
    inputFill: AppThemeColorsLight.inputFill,
    inputBorder: AppThemeColorsLight.inputBorder,
    formCard: AppThemeColorsLight.surfaceHigh,
    success: AppThemeColorsLight.success,
    successTint: AppThemeColorsLight.successTint,
    error: AppThemeColorsLight.error,
    errorTint: AppThemeColorsLight.errorTint,
    destructiveSolid: AppThemeColorsLight.destructiveSolid,
    warning: AppThemeColorsLight.warning,
    info: AppThemeColorsLight.info,
    activeEventDot: AppThemeColorsLight.success,
    highlight: AppThemeColorsLight.accent,
    bookmark: AppThemeColorsLight.primaryAccent,
    google: AppThemeColors.google,
    apple: Color(0xFF000350),
    overlay: AppThemeColorsLight.modalScrim,
    shimmer: AppThemeColorsLight.neutral600,
    photoSlot: AppThemeColorsLight.neutral850,
    tipsBackground: AppThemeColorsLight.surfaceHigh,
    enrollDisabled: Color(0x80E6E9FF),
    shadowSoft: AppThemeColorsLight.shadowSoft,
    shadowMedium: AppThemeColorsLight.shadowMedium,
    tabUnselectedText: AppThemeColorsLight.tabUnselectedText,
    tabDivider: AppThemeColorsLight.border,
  );
}

/// Resolves the palette that matches the current theme brightness.
extension AppPaletteContext on BuildContext {
  AppPalette get colors => Theme.of(this).brightness == Brightness.dark
      ? AppPalette.dark
      : AppPalette.light;
}
