import 'package:flutter/material.dart';

/// Size, radius, spacing, shadow, elevation, and motion tokens mapped from the
/// Figma MultiAI design system.
abstract class AppThemeMetrics {
  AppThemeMetrics._();

  // Radius (Figma: rounded=4, round-md=6, rounded-lg=8, round-xl=12, round-2xl=16).
  static const double radiusXs = 4.0;
  static const double radiusSm = 6.0;
  static const double radiusMd = 8.0;
  static const double radiusLg = 12.0;
  static const double radiusXl = 16.0;
  static const double radiusXxl = 24.0;
  static const double radiusPill = 999.0;

  // Spacing. 4pt Tailwind scale used across Figma (gap-2..gap-6, p-1..p-6).
  static const double spacing2xs = 2.0;
  static const double spacingXs = 4.0;
  static const double spacingXsSm = 6.0;
  static const double spacingSm = 8.0;
  static const double spacingSmMd = 12.0;
  static const double spacingMd = 16.0;
  static const double spacingMdLg = 20.0;
  static const double spacingLg = 24.0;
  static const double spacingXl = 32.0;
  static const double spacingXxl = 40.0;
  static const double spacing3xl = 56.0;

  // Border widths (Figma: border/stroke-1=1, drawer/OTP=1.5, stroke-2=2).
  static const double borderHairline = 0.5;
  static const double borderThin = 1.0;
  static const double borderThick = 1.5;
  static const double borderFocus = 2.0;

  // Elevation.
  static const double elevationNone = 0.0;
  static const double elevationLow = 1.0;
  static const double elevationMedium = 3.0;
  static const double elevationHigh = 6.0;

  // Backdrop blur (Figma: Background blur/background blur-lg = 24).
  static const double backdropBlurSm = 4.0;
  static const double backdropBlurLg = 24.0;

  // Icon sizes (Figma: 16, 20, 22, 24, 28).
  static const double iconXs = 16.0;
  static const double iconSm = 20.0;
  static const double iconMd = 22.0;
  static const double iconLg = 24.0;
  static const double iconXl = 28.0;

  // Component heights & navigation bar measurements (Figma: nav bar=66, pill=48).
  static const double buttonHeightSm = 40.0;
  static const double buttonHeight = 48.0;
  static const double buttonHeightLg = 56.0;
  static const double navBarHeight = 66.0;
  static const double navBarMaxWidth = 368.0;
  static const double navPillHeight = 48.0;
  static const double navPillPaddingH = 18.0;
  static const double navFadeHeight = 112.0;

  // Mascot illustration sizes (Figma intrinsic aspect ratio 135x138).
  static const double mascotSizeSm = 56.0;
  static const double mascotSizeMd = 135.0;
  static const double mascotSizeLg = 180.0;
  static const double mascotAspectRatio = 135.0 / 138.0;

  // Opacity scale (Figma: state-disabled=0.5, opacity-70=0.7).
  static const double opacityDisabled = 0.5;
  static const double opacityMuted = 0.7;
  static const double opacityHover = 0.08;
  static const double opacityPressed = 0.12;
  static const double opacityNavGlow = 0.22;

  // Shadows (exact Figma effect styles).
  static const List<BoxShadow> shadowXs = [
    BoxShadow(
      color: Color(0x0D0A0D12), // #0A0D12 @ 5%
      offset: Offset(0, 1),
      blurRadius: 2,
      spreadRadius: 0,
    ),
  ];

  static const List<BoxShadow> shadowSoft = [
    BoxShadow(
      color: Color(0x0A000000), // #000000 @ 4%
      offset: Offset(0, 1),
      blurRadius: 4,
      spreadRadius: 0,
    ),
  ];

  static const List<BoxShadow> shadowSm = [
    BoxShadow(
      color: Color(0x14000000), // #000000 @ 8%
      offset: Offset(0, 4),
      blurRadius: 12,
      spreadRadius: -4,
    ),
  ];

  static const List<BoxShadow> shadowMd = [
    BoxShadow(
      color: Color(0x1A000000), // #000000 @ 10%
      offset: Offset(0, 4),
      blurRadius: 6,
      spreadRadius: -1,
    ),
  ];

  static const List<BoxShadow> shadowLg = [
    BoxShadow(
      color: Color(0x1A000000), // #000000 @ 10%
      offset: Offset(0, 10),
      blurRadius: 15,
      spreadRadius: -3,
    ),
  ];

  static const List<BoxShadow> shadow3xl = [
    BoxShadow(
      color: Color(0x1F000000), // #000000 @ 12%
      offset: Offset(0, 25),
      blurRadius: 50,
      spreadRadius: -12,
    ),
  ];

  static const List<BoxShadow> navActiveShadow = [
    BoxShadow(
      color: Color(0x40000000), // #000000 @ 25%
      offset: Offset(0, 3),
      blurRadius: 4,
      spreadRadius: 0,
    ),
  ];

  // Motion durations.
  static const Duration durationFast = Duration(milliseconds: 150);
  static const Duration durationMedium = Duration(milliseconds: 250);
  static const Duration durationSlow = Duration(milliseconds: 400);

  // Motion curves.
  static const Curve curveStandard = Curves.easeInOutCubic;
  static const Curve curveEmphasized = Curves.easeOutCubic;

  // Card and layout measurements.
  static const double authFormMaxWidth = 375.0;
  static const double otpCellHeight = 64.0;
  static const double otpActiveRingWidth = 3.0;
  static const double activeCardAspectWidth = 358.0;
  static const double activeCardBreakpoint = 350.0;
  static const double statusDotSize = 10.0;
  static const double notifDotSize = 8.0;
  static const double emptyStatePadding = 32.0;

  // Adaptive breakpoint for switching to large-screen layouts.
  static const double largeScreenMinWidth = 600.0;
}
