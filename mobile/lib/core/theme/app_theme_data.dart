import 'package:flutter/material.dart';

import 'app_theme_colors.dart';
import 'app_theme_colors_light.dart';
import 'app_theme_metrics.dart';
import 'app_theme_text_styles.dart';

/// ThemeData factory for the app, aligned with the Figma MultiAI design system.
abstract class AppThemeData {
  AppThemeData._();

  // ── Dark Theme (Figma `Primary` collection — Dark Mode) ───────────────────
  static ThemeData get darkTheme {
    final textTheme = AppThemeTextStyles.textTheme(
      primary: AppThemeColors.primaryText,
      secondary: AppThemeColors.secondaryText,
      hint: AppThemeColors.hintText,
      displayColor: AppThemeColors.primaryAccent,
    );

    return ThemeData(
      brightness: Brightness.dark,
      useMaterial3: true,
      primaryColor: AppThemeColors.primaryAccent,
      scaffoldBackgroundColor: AppThemeColors.background,
      cardColor: AppThemeColors.card,
      splashFactory: InkRipple.splashFactory,
      colorScheme: const ColorScheme.dark(
        primary: AppThemeColors.primaryAccent,
        onPrimary: AppThemeColors.onPrimary,
        secondary: AppThemeColors.secondary,
        onSecondary: AppThemeColors.secondaryForeground,
        tertiary: AppThemeColors.accent,
        onTertiary: AppThemeColors.accentForeground,
        surface: AppThemeColors.surface,
        surfaceContainerHighest: AppThemeColors.surfaceHigh,
        onSurface: AppThemeColors.primaryText,
        onSurfaceVariant: AppThemeColors.secondaryText,
        error: AppThemeColors.error,
        onError: Colors.white,
        outline: AppThemeColors.border,
        outlineVariant: AppThemeColors.inputBorder,
      ),
      appBarTheme: AppBarTheme(
        backgroundColor: AppThemeColors.background,
        foregroundColor: AppThemeColors.primaryText,
        elevation: AppThemeMetrics.elevationNone,
        scrolledUnderElevation: AppThemeMetrics.elevationNone,
        centerTitle: false,
        titleTextStyle: AppThemeTextStyles.headerSmBold(
          color: AppThemeColors.primaryAccent,
        ),
      ),
      elevatedButtonTheme: ElevatedButtonThemeData(
        style: ElevatedButton.styleFrom(
          backgroundColor: AppThemeColors.button,
          foregroundColor: AppThemeColors.onPrimary,
          disabledBackgroundColor: AppThemeColors.button.withValues(
            alpha: AppThemeMetrics.opacityDisabled,
          ),
          disabledForegroundColor: AppThemeColors.onPrimary.withValues(
            alpha: AppThemeMetrics.opacityMuted,
          ),
          elevation: AppThemeMetrics.elevationNone,
          minimumSize: const Size.fromHeight(AppThemeMetrics.buttonHeight),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(AppThemeMetrics.radiusMd),
          ),
          textStyle: AppThemeTextStyles.buttonTextStyle,
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          foregroundColor: AppThemeColors.primaryAccent,
          side: const BorderSide(
            color: AppThemeColors.border,
            width: AppThemeMetrics.borderThin,
          ),
          minimumSize: const Size.fromHeight(AppThemeMetrics.buttonHeight),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(AppThemeMetrics.radiusMd),
          ),
          backgroundColor: Colors.transparent,
          textStyle: AppThemeTextStyles.paragraphSmMedium(),
        ),
      ),
      textButtonTheme: TextButtonThemeData(
        style: TextButton.styleFrom(
          foregroundColor: AppThemeColors.accent,
          textStyle: AppThemeTextStyles.paragraphSmSemiBold(),
        ),
      ),
      textTheme: textTheme,
      inputDecorationTheme: InputDecorationTheme(
        border: _inputBorder(AppThemeColors.inputBorder),
        enabledBorder: _inputBorder(AppThemeColors.inputBorder),
        focusedBorder: _inputBorder(
          AppThemeColors.primaryAccent,
          width: AppThemeMetrics.borderThick,
        ),
        errorBorder: _inputBorder(
          AppThemeColors.error,
          width: AppThemeMetrics.borderThick,
        ),
        focusedErrorBorder: _inputBorder(
          AppThemeColors.error,
          width: AppThemeMetrics.borderThick,
        ),
        filled: true,
        fillColor: AppThemeColors.inputFill,
        hintStyle: AppThemeTextStyles.paragraphMdRegular(
          color: AppThemeColors.secondaryText,
        ),
        labelStyle: AppThemeTextStyles.paragraphMdMedium(
          color: AppThemeColors.primaryText,
        ),
        prefixIconColor: AppThemeColors.secondaryText,
        suffixIconColor: AppThemeColors.secondaryText,
        contentPadding: const EdgeInsets.symmetric(
          horizontal: AppThemeMetrics.spacingMd,
          vertical: AppThemeMetrics.spacingSmMd,
        ),
      ),
      cardTheme: CardThemeData(
        color: AppThemeColors.card,
        elevation: AppThemeMetrics.elevationNone,
        shadowColor: AppThemeColors.shadowSoft,
        margin: EdgeInsets.zero,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(AppThemeMetrics.radiusLg),
          side: const BorderSide(
            color: AppThemeColors.border,
            width: AppThemeMetrics.borderThin,
          ),
        ),
      ),
      chipTheme: ChipThemeData(
        backgroundColor: AppThemeColors.surface,
        selectedColor: AppThemeColors.selected,
        side: const BorderSide(
          color: AppThemeColors.border,
          width: AppThemeMetrics.borderThin,
        ),
        labelStyle: AppThemeTextStyles.paragraphSmMedium(
          color: AppThemeColors.primaryText,
        ),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(AppThemeMetrics.radiusSm),
        ),
      ),
      switchTheme: SwitchThemeData(
        thumbColor: WidgetStateProperty.all(Colors.white),
        trackColor: WidgetStateProperty.resolveWith((states) {
          if (states.contains(WidgetState.selected)) {
            return AppThemeColors.primaryAccent;
          }
          return AppThemeColors.inputFill;
        }),
        trackOutlineColor: WidgetStateProperty.all(Colors.transparent),
      ),
      snackBarTheme: SnackBarThemeData(
        behavior: SnackBarBehavior.floating,
        backgroundColor: AppThemeColors.surfaceHigh,
        contentTextStyle: textTheme.bodyMedium,
        actionTextColor: AppThemeColors.primaryAccent,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(AppThemeMetrics.radiusLg),
        ),
      ),
      bottomSheetTheme: const BottomSheetThemeData(
        backgroundColor: AppThemeColors.sidebarBackground,
        surfaceTintColor: Colors.transparent,
        showDragHandle: true,
        dragHandleColor: AppThemeColors.mutedForeground,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.vertical(
            top: Radius.circular(AppThemeMetrics.radiusXxl),
          ),
        ),
      ),
      dialogTheme: DialogThemeData(
        backgroundColor: AppThemeColors.card,
        surfaceTintColor: Colors.transparent,
        elevation: AppThemeMetrics.elevationMedium,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(AppThemeMetrics.radiusLg),
          side: const BorderSide(
            color: AppThemeColors.border,
            width: AppThemeMetrics.borderThin,
          ),
        ),
        titleTextStyle: AppThemeTextStyles.textLgBold(
          color: AppThemeColors.primaryText,
        ),
        contentTextStyle: AppThemeTextStyles.paragraphSmRegular(
          color: AppThemeColors.secondaryText,
        ),
      ),
      dividerTheme: const DividerThemeData(
        color: AppThemeColors.divider,
        thickness: AppThemeMetrics.borderThin,
        space: AppThemeMetrics.spacingMd,
      ),
      iconTheme: const IconThemeData(
        color: AppThemeColors.primaryText,
        size: AppThemeMetrics.iconMd,
      ),
      progressIndicatorTheme: const ProgressIndicatorThemeData(
        color: AppThemeColors.primaryAccent,
        linearTrackColor: AppThemeColors.border,
      ),
    );
  }

  // ── Light Theme (Figma `Primary` collection — Light Mode) ─────────────────
  static ThemeData get lightTheme {
    final textTheme = AppThemeTextStyles.textTheme(
      primary: AppThemeColorsLight.primaryText,
      secondary: AppThemeColorsLight.secondaryText,
      hint: AppThemeColorsLight.hintText,
      displayColor: AppThemeColorsLight.primaryAccent,
    );

    return ThemeData(
      brightness: Brightness.light,
      useMaterial3: true,
      primaryColor: AppThemeColorsLight.primaryAccent,
      scaffoldBackgroundColor: AppThemeColorsLight.background,
      cardColor: AppThemeColorsLight.card,
      splashFactory: InkRipple.splashFactory,
      colorScheme: const ColorScheme.light(
        primary: AppThemeColorsLight.primaryAccent,
        onPrimary: AppThemeColorsLight.onPrimary,
        secondary: AppThemeColorsLight.secondary,
        onSecondary: AppThemeColorsLight.secondaryForeground,
        tertiary: AppThemeColorsLight.accent,
        onTertiary: AppThemeColorsLight.onPrimary,
        surface: AppThemeColorsLight.surface,
        surfaceContainerHighest: AppThemeColorsLight.surfaceHigh,
        onSurface: AppThemeColorsLight.primaryText,
        onSurfaceVariant: AppThemeColorsLight.secondaryText,
        error: AppThemeColorsLight.error,
        onError: Colors.white,
        outline: AppThemeColorsLight.border,
        outlineVariant: AppThemeColorsLight.ring,
      ),
      appBarTheme: AppBarTheme(
        backgroundColor: AppThemeColorsLight.background,
        foregroundColor: AppThemeColorsLight.primaryAccent,
        elevation: AppThemeMetrics.elevationNone,
        scrolledUnderElevation: AppThemeMetrics.elevationNone,
        centerTitle: false,
        titleTextStyle: AppThemeTextStyles.headerSmBold(
          color: AppThemeColorsLight.primaryAccent,
        ),
      ),
      elevatedButtonTheme: ElevatedButtonThemeData(
        style: ElevatedButton.styleFrom(
          backgroundColor: AppThemeColorsLight.button,
          foregroundColor: AppThemeColorsLight.onPrimary,
          disabledBackgroundColor: AppThemeColorsLight.button.withValues(
            alpha: AppThemeMetrics.opacityDisabled,
          ),
          disabledForegroundColor: AppThemeColorsLight.onPrimary.withValues(
            alpha: AppThemeMetrics.opacityMuted,
          ),
          elevation: AppThemeMetrics.elevationNone,
          minimumSize: const Size.fromHeight(AppThemeMetrics.buttonHeight),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(AppThemeMetrics.radiusMd),
          ),
          textStyle: AppThemeTextStyles.buttonTextStyle,
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          foregroundColor: AppThemeColorsLight.primaryAccent,
          side: const BorderSide(
            color: AppThemeColorsLight.border,
            width: AppThemeMetrics.borderThin,
          ),
          minimumSize: const Size.fromHeight(AppThemeMetrics.buttonHeight),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(AppThemeMetrics.radiusMd),
          ),
          backgroundColor: AppThemeColorsLight.surfaceHigh,
          textStyle: AppThemeTextStyles.paragraphSmMedium(),
        ),
      ),
      textButtonTheme: TextButtonThemeData(
        style: TextButton.styleFrom(
          foregroundColor: AppThemeColorsLight.accent,
          textStyle: AppThemeTextStyles.paragraphSmSemiBold(),
        ),
      ),
      textTheme: textTheme,
      inputDecorationTheme: InputDecorationTheme(
        border: _inputBorder(AppThemeColorsLight.inputBorder),
        enabledBorder: _inputBorder(AppThemeColorsLight.inputBorder),
        focusedBorder: _inputBorder(
          AppThemeColorsLight.primaryAccent,
          width: AppThemeMetrics.borderThick,
        ),
        errorBorder: _inputBorder(
          AppThemeColorsLight.error,
          width: AppThemeMetrics.borderThick,
        ),
        focusedErrorBorder: _inputBorder(
          AppThemeColorsLight.error,
          width: AppThemeMetrics.borderThick,
        ),
        filled: true,
        fillColor: AppThemeColorsLight.inputFill,
        hintStyle: AppThemeTextStyles.paragraphMdRegular(
          color: AppThemeColorsLight.hintText,
        ),
        labelStyle: AppThemeTextStyles.paragraphMdMedium(
          color: AppThemeColorsLight.primaryText,
        ),
        prefixIconColor: AppThemeColorsLight.secondaryText,
        suffixIconColor: AppThemeColorsLight.secondaryText,
        contentPadding: const EdgeInsets.symmetric(
          horizontal: AppThemeMetrics.spacingMd,
          vertical: AppThemeMetrics.spacingSmMd,
        ),
      ),
      cardTheme: CardThemeData(
        color: AppThemeColorsLight.card,
        elevation: AppThemeMetrics.elevationNone,
        shadowColor: AppThemeColorsLight.shadowSoft,
        margin: EdgeInsets.zero,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(AppThemeMetrics.radiusLg),
          side: const BorderSide(
            color: AppThemeColorsLight.border,
            width: AppThemeMetrics.borderThin,
          ),
        ),
      ),
      chipTheme: ChipThemeData(
        backgroundColor: AppThemeColorsLight.surfaceHigh,
        selectedColor: AppThemeColorsLight.accentSurface,
        side: const BorderSide(
          color: AppThemeColorsLight.border,
          width: AppThemeMetrics.borderThin,
        ),
        labelStyle: AppThemeTextStyles.paragraphSmMedium(
          color: AppThemeColorsLight.secondaryText,
        ),
        secondaryLabelStyle: AppThemeTextStyles.paragraphSmMedium(
          color: AppThemeColorsLight.accentForeground,
        ),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(AppThemeMetrics.radiusSm),
        ),
      ),
      switchTheme: SwitchThemeData(
        thumbColor: WidgetStateProperty.all(Colors.white),
        trackColor: WidgetStateProperty.resolveWith((states) {
          if (states.contains(WidgetState.selected)) {
            return AppThemeColorsLight.primaryAccent;
          }
          return AppThemeColorsLight.ring;
        }),
        trackOutlineColor: WidgetStateProperty.all(Colors.transparent),
      ),
      snackBarTheme: SnackBarThemeData(
        behavior: SnackBarBehavior.floating,
        backgroundColor: AppThemeColorsLight.primaryText,
        contentTextStyle: AppThemeTextStyles.paragraphSmRegular(
          color: Colors.white,
        ),
        actionTextColor: AppThemeColorsLight.ring,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(AppThemeMetrics.radiusLg),
        ),
      ),
      bottomSheetTheme: const BottomSheetThemeData(
        backgroundColor: AppThemeColorsLight.sidebarBackground,
        surfaceTintColor: Colors.transparent,
        showDragHandle: true,
        dragHandleColor: AppThemeColorsLight.mutedForeground,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.vertical(
            top: Radius.circular(AppThemeMetrics.radiusXxl),
          ),
          side: BorderSide(
            color: AppThemeColorsLight.border,
            width: AppThemeMetrics.borderThick,
          ),
        ),
      ),
      dialogTheme: DialogThemeData(
        backgroundColor: AppThemeColorsLight.card,
        surfaceTintColor: Colors.transparent,
        elevation: AppThemeMetrics.elevationMedium,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(AppThemeMetrics.radiusLg),
          side: const BorderSide(
            color: AppThemeColorsLight.border,
            width: AppThemeMetrics.borderThin,
          ),
        ),
        titleTextStyle: AppThemeTextStyles.textLgBold(
          color: AppThemeColorsLight.primaryText,
        ),
        contentTextStyle: AppThemeTextStyles.paragraphSmRegular(
          color: AppThemeColorsLight.secondaryText,
        ),
      ),
      dividerTheme: const DividerThemeData(
        color: AppThemeColorsLight.divider,
        thickness: AppThemeMetrics.borderThin,
        space: AppThemeMetrics.spacingMd,
      ),
      iconTheme: const IconThemeData(
        color: AppThemeColorsLight.primaryText,
        size: AppThemeMetrics.iconMd,
      ),
      progressIndicatorTheme: const ProgressIndicatorThemeData(
        color: AppThemeColorsLight.primaryAccent,
        linearTrackColor: AppThemeColorsLight.ring,
      ),
    );
  }

  static OutlineInputBorder _inputBorder(
    Color color, {
    double width = AppThemeMetrics.borderThin,
  }) {
    return OutlineInputBorder(
      borderRadius: BorderRadius.circular(AppThemeMetrics.radiusMd),
      borderSide: BorderSide(color: color, width: width),
    );
  }
}
