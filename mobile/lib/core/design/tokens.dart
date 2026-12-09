import 'package:flutter/material.dart';

/// Figma ui (multiai-dev) variables. The single source for the redesigned
/// screens; same values as pwa/src/styles.css.
abstract final class MColors {
  static const primary = Color(0xFF0006B1);
  static const primaryForeground = Color(0xFFFFFFFF);
  static const foreground = Color(0xFF000350);
  static const mutedForeground = Color(0xFF54588B);
  static const secondary = Color(0xFFE6E9FF);
  static const secondaryForeground = Color(0xFF000585);
  static const border = Color(0xFFE6E9FF);
  static const muted = Color(0xFFF9FAFF);
  static const input = Color(0xFFF9FAFF);
  static const ring = Color(0xFFD9DDFF);
  static const accent = Color(0xFFECFEFF);
  static const accentForeground = Color(0xFF0092B8);
  static const destructive = Color(0xFFE7000B);
  static const success = Color(0xFF10B981);
  static const warning = Color(0xFFF59E0B);
  static const favoriteHeart = Color(0xFFFF4D6D);
  static const background = Color(0xFFFFFFFF);
  static const card = Color(0xFFFFFFFF);
  static const blue50 = Color(0xFFFAFAFA);
  static const photoBarScrim = Color(0x99000000);
  static const photoBarScrimClear = Color(0x00000000);
  static const favoriteShadow = Color(0x66000000);
  static const popupShadow = Color(0x33000000);
  static const folderFrontGradient = [
    Color(0xA8E4E6E9),
    Color(0xA88FD2FF),
    Color(0xA8FB752D),
  ];
}

/// Dark values, the previous palette (Profile's theme switch).
abstract final class MColorsDark {
  static const accent = Color(0xFF181A5C);
  static const accentForeground = Color(0xFF5EE3F7);
  static const input = Color(0x24F9FAFF);
  static const ring = Color(0xFF7B83F2);
  static const destructive = Color(0xFFF5444A);
  static const secondaryForeground = Color(0xFFD9DDFF);
  static const background = Color(0xFF00012C);
  static const foreground = Color(0xFFF9FAFF);
  static const card = Color(0xFF0A0B3B);
  static const primary = Color(0xFFD9DDFF);
  static const primaryForeground = Color(0xFF00012C);
  static const secondary = Color(0xFF14165A);
  static const muted = Color(0xFF0F1048);
  static const mutedForeground = Color(0xFFA9AED8);
  static const border = Color(0x1AF9FAFF);
}

/// The theme's colours. Screens read them with `context.m`, so the same widget
/// works in the Figma light theme and the dark one.
@immutable
class MPalette extends ThemeExtension<MPalette> {
  const MPalette({
    required this.brightness,
    required this.primary,
    required this.primaryForeground,
    required this.foreground,
    required this.mutedForeground,
    required this.secondary,
    required this.secondaryForeground,
    required this.border,
    required this.muted,
    required this.input,
    required this.ring,
    required this.accent,
    required this.accentForeground,
    required this.destructive,
    required this.background,
    required this.card,
  });

  final Brightness brightness;
  final Color primary;
  final Color primaryForeground;
  final Color foreground;
  final Color mutedForeground;
  final Color secondary;
  final Color secondaryForeground;
  final Color border;
  final Color muted;
  final Color input;
  final Color ring;
  final Color accent;
  final Color accentForeground;
  final Color destructive;
  final Color background;
  final Color card;

  Color get success => MColors.success;
  Color get warning => MColors.warning;
  Color get favoriteHeart => MColors.favoriteHeart;
  bool get isDark => brightness == Brightness.dark;

  static const light = MPalette(
    brightness: Brightness.light,
    primary: MColors.primary,
    primaryForeground: MColors.primaryForeground,
    foreground: MColors.foreground,
    mutedForeground: MColors.mutedForeground,
    secondary: MColors.secondary,
    secondaryForeground: MColors.secondaryForeground,
    border: MColors.border,
    muted: MColors.muted,
    input: MColors.input,
    ring: MColors.ring,
    accent: MColors.accent,
    accentForeground: MColors.accentForeground,
    destructive: MColors.destructive,
    background: MColors.background,
    card: MColors.card,
  );

  static const dark = MPalette(
    brightness: Brightness.dark,
    primary: MColorsDark.primary,
    primaryForeground: MColorsDark.primaryForeground,
    foreground: MColorsDark.foreground,
    mutedForeground: MColorsDark.mutedForeground,
    secondary: MColorsDark.secondary,
    secondaryForeground: MColorsDark.secondaryForeground,
    border: MColorsDark.border,
    muted: MColorsDark.muted,
    input: MColorsDark.input,
    ring: MColorsDark.ring,
    accent: MColorsDark.accent,
    accentForeground: MColorsDark.accentForeground,
    destructive: MColorsDark.destructive,
    background: MColorsDark.background,
    card: MColorsDark.card,
  );

  @override
  MPalette copyWith() => this;

  @override
  MPalette lerp(MPalette? other, double t) {
    if (other == null) return this;
    Color c(Color a, Color b) => Color.lerp(a, b, t)!;
    return MPalette(
      brightness: t < .5 ? brightness : other.brightness,
      primary: c(primary, other.primary),
      primaryForeground: c(primaryForeground, other.primaryForeground),
      foreground: c(foreground, other.foreground),
      mutedForeground: c(mutedForeground, other.mutedForeground),
      secondary: c(secondary, other.secondary),
      secondaryForeground: c(secondaryForeground, other.secondaryForeground),
      border: c(border, other.border),
      muted: c(muted, other.muted),
      input: c(input, other.input),
      ring: c(ring, other.ring),
      accent: c(accent, other.accent),
      accentForeground: c(accentForeground, other.accentForeground),
      destructive: c(destructive, other.destructive),
      background: c(background, other.background),
      card: c(card, other.card),
    );
  }
}

extension MPaletteContext on BuildContext {
  /// The redesign's colours for the current theme.
  MPalette get m => Theme.of(this).extension<MPalette>() ?? MPalette.light;
}

abstract final class MRadius {
  static const md = 6.0;
  static const lg = 8.0;
  static const xl = 12.0;
  static const xxl = 16.0;
}

abstract final class MShadows {
  static const xs = [BoxShadow(color: Color(0x0D0A0D12), offset: Offset(0, 1), blurRadius: 2)];
  static const sm = [BoxShadow(color: Color(0x14000000), offset: Offset(0, 4), blurRadius: 12, spreadRadius: -4)];
  static const md = [BoxShadow(color: Color(0x1A000000), offset: Offset(0, 4), blurRadius: 6, spreadRadius: -1)];
  static const tabPill = [BoxShadow(color: Color(0x40000000), offset: Offset(0, 3), blurRadius: 2)];
  static const folderLogo = [BoxShadow(color: Color(0x40000000), blurRadius: 2, offset: Offset(0, 1))];
  static const folderPaper = [
    BoxShadow(color: Color(0x40092273), offset: Offset(-2, 0), blurRadius: 3.5),
    BoxShadow(color: Color(0x80092273), offset: Offset(3, 4), blurRadius: 10.5, spreadRadius: -2),
  ];
  static const onboardingMascot = [BoxShadow(color: Color(0x73000350), blurRadius: 40, offset: Offset(0, 30))];
}

/// Figma type scale. `paragraph*` is DM Sans, `header*` is Plus Jakarta Sans
/// (a variable font: the weight is also set on its `wght` axis).
abstract final class MText {
  static const _dm = 'DMSans';
  static const _jakarta = 'PlusJakartaSans';

  static TextStyle _p(double size, double height, FontWeight weight) => TextStyle(
    fontFamily: _dm,
    fontSize: size,
    height: height / size,
    fontWeight: weight,
    leadingDistribution: TextLeadingDistribution.even,
  );

  static TextStyle _h(double size, double height, FontWeight weight, {double tracking = 0}) => TextStyle(
    fontFamily: _jakarta,
    fontSize: size,
    height: height / size,
    fontWeight: weight,
    fontVariations: [FontVariation('wght', weight.value.toDouble())],
    letterSpacing: tracking,
    leadingDistribution: TextLeadingDistribution.even,
  );

  // paragraph-*
  static final xs = _p(12, 18, FontWeight.w400);
  static final sm = _p(14, 20, FontWeight.w400);
  static final smMedium = _p(14, 20, FontWeight.w500);
  static final smSemibold = _p(14, 20, FontWeight.w600);
  static final md = _p(16, 24, FontWeight.w400);
  static final mdMedium = _p(16, 24, FontWeight.w500);
  static final mdSemibold = _p(16, 24, FontWeight.w600);
  static final lg = _p(18, 28, FontWeight.w400);
  static final lgMedium = _p(18, 28, FontWeight.w500);
  static final lgSemibold = _p(18, 28, FontWeight.w600);
  static final xlMedium = _p(20, 30, FontWeight.w500);
  static final xlSemibold = _p(20, 30, FontWeight.w600);

  // header-*
  static final hXsSemibold = _h(24, 32, FontWeight.w600);
  static final hXsBold = _h(24, 32, FontWeight.w700);
  static final hSmSemibold = _h(30, 38, FontWeight.w600);
  static final hSmBold = _h(30, 38, FontWeight.w700);
  static final hMdSemibold = _h(36, 44, FontWeight.w600, tracking: -0.72);
  static TextStyle jakarta(double size, double height, FontWeight weight) => _h(size, height, weight);
}
