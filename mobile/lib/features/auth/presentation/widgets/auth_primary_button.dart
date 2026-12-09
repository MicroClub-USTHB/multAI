import 'package:flutter/material.dart';

import '../../../../core/theme/app_palette.dart';
import '../../../../core/theme/app_theme_metrics.dart';
import '../../../../core/theme/app_theme_text_styles.dart';

/// Full-width primary auth CTA button using the Figma `ElevatedButtonTheme`
/// and `shadowXs` elevation token, plus the Figma disabled state (`inputFill`
/// background, `border` stroke, and `mutedForeground` label).
class AuthPrimaryButton extends StatelessWidget {
  final String label;
  final bool isLoading;
  final bool enabled;
  final VoidCallback? onPressed;

  const AuthPrimaryButton({
    super.key,
    required this.label,
    required this.isLoading,
    this.enabled = true,
    required this.onPressed,
  });

  @override
  Widget build(BuildContext context) {
    final colors = context.colors;
    final isDisabled = !enabled && !isLoading;

    if (isDisabled) {
      return SizedBox(
        height: AppThemeMetrics.buttonHeight,
        width: double.infinity,
        child: ElevatedButton(
          onPressed: null,
          style: ElevatedButton.styleFrom(
            disabledBackgroundColor: colors.inputFill,
            disabledForegroundColor: colors.mutedForeground,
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
              color: colors.mutedForeground,
            ),
          ),
        ),
      );
    }

    return DecoratedBox(
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(AppThemeMetrics.radiusMd),
        boxShadow: isLoading ? const [] : AppThemeMetrics.shadowXs,
      ),
      child: SizedBox(
        height: AppThemeMetrics.buttonHeight,
        width: double.infinity,
        child: ElevatedButton(
          onPressed: isLoading ? null : onPressed,
          child: isLoading
              ? SizedBox(
                  height: AppThemeMetrics.iconSm,
                  width: AppThemeMetrics.iconSm,
                  child: CircularProgressIndicator(
                    strokeWidth: AppThemeMetrics.borderFocus,
                    color: colors.onPrimary,
                  ),
                )
              : Text(
                  label,
                  style: AppThemeTextStyles.paragraphMdMedium(
                    color: colors.onPrimary,
                  ),
                ),
        ),
      ),
    );
  }
}
