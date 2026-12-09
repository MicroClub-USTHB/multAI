import 'package:flutter/material.dart';

import '../../../../core/theme/app_palette.dart';
import '../../../../core/theme/app_theme_metrics.dart';
import '../../../../core/theme/app_theme_text_styles.dart';

/// Full-width secondary auth button matching the Figma `secondary` surface
/// (`#E6E9FF` light / `#262626` dark) and `secondaryForeground` text token.
class AuthSecondaryButton extends StatelessWidget {
  final String label;
  final VoidCallback? onPressed;

  const AuthSecondaryButton({
    super.key,
    required this.label,
    required this.onPressed,
  });

  @override
  Widget build(BuildContext context) {
    final colors = context.colors;

    return SizedBox(
      height: AppThemeMetrics.buttonHeight,
      width: double.infinity,
      child: ElevatedButton(
        onPressed: onPressed,
        style: ElevatedButton.styleFrom(
          backgroundColor: colors.secondary,
          foregroundColor: colors.secondaryForeground,
          disabledBackgroundColor: colors.secondary.withValues(
            alpha: AppThemeMetrics.opacityDisabled,
          ),
          disabledForegroundColor: colors.secondaryForeground.withValues(
            alpha: AppThemeMetrics.opacityMuted,
          ),
          elevation: AppThemeMetrics.elevationNone,
          minimumSize: const Size.fromHeight(AppThemeMetrics.buttonHeight),
          side: BorderSide(
            color: colors.border,
            width: AppThemeMetrics.borderThin,
          ),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(AppThemeMetrics.radiusMd),
          ),
        ),
        child: Text(
          label,
          style: AppThemeTextStyles.paragraphMdMedium(
            color: colors.secondaryForeground,
          ),
        ),
      ),
    );
  }
}
