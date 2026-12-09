import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../theme/app_theme_data.dart';
import 'tokens.dart';

/// App themes for the redesign. They start from the previous themes, so any
/// widget still reading `context.colors` keeps working, and add the Figma
/// palette ([MPalette]) and fonts on top.
abstract final class MTheme {
  static ThemeData get light => _build(AppThemeData.lightTheme, MPalette.light);
  static ThemeData get dark => _build(AppThemeData.darkTheme, MPalette.dark);

  static ThemeData _build(ThemeData base, MPalette p) {
    final scheme = base.colorScheme.copyWith(
      brightness: p.brightness,
      primary: p.primary,
      onPrimary: p.primaryForeground,
      secondary: p.secondary,
      onSecondary: p.secondaryForeground,
      surface: p.background,
      onSurface: p.foreground,
      onSurfaceVariant: p.mutedForeground,
      outline: p.border,
      outlineVariant: p.border,
      error: p.destructive,
      onError: Colors.white,
      surfaceContainerHighest: p.muted,
    );
    final text = base.textTheme.apply(fontFamily: 'DMSans', bodyColor: p.foreground, displayColor: p.foreground);
    return base.copyWith(
      colorScheme: scheme,
      primaryColor: p.primary,
      scaffoldBackgroundColor: p.background,
      canvasColor: p.background,
      cardColor: p.card,
      dividerColor: p.border,
      textTheme: text,
      primaryTextTheme: text,
      splashFactory: InkSparkle.splashFactory,
      appBarTheme: base.appBarTheme.copyWith(
        backgroundColor: p.background,
        foregroundColor: p.foreground,
        systemOverlayStyle: p.isDark ? SystemUiOverlayStyle.light : SystemUiOverlayStyle.dark,
      ),
      bottomSheetTheme: BottomSheetThemeData(
        backgroundColor: p.card,
        surfaceTintColor: Colors.transparent,
        showDragHandle: false,
        shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(MRadius.xxl))),
      ),
      dialogTheme: DialogThemeData(
        backgroundColor: p.card,
        surfaceTintColor: Colors.transparent,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(MRadius.xxl)),
      ),
      snackBarTheme: SnackBarThemeData(
        behavior: SnackBarBehavior.floating,
        backgroundColor: p.foreground,
        contentTextStyle: MText.sm.copyWith(color: p.background),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(MRadius.lg)),
      ),
      progressIndicatorTheme: ProgressIndicatorThemeData(color: p.primary, linearTrackColor: p.secondary),
      textSelectionTheme: TextSelectionThemeData(
        cursorColor: p.primary,
        selectionColor: p.ring.withValues(alpha: .6),
        selectionHandleColor: p.primary,
      ),
      extensions: [...base.extensions.values.where((e) => e is! MPalette), p],
    );
  }
}
