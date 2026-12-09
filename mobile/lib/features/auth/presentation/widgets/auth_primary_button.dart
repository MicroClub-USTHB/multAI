import 'package:flutter/material.dart';

import '../../../../core/theme/app_palette.dart';
import '../../../../core/theme/app_theme_metrics.dart';
import '../../../../core/theme/app_theme_text_styles.dart';

/// Full-width primary auth CTA button using the Figma `ElevatedButtonTheme`
/// and `shadowXs` elevation token.
class AuthPrimaryButton extends StatelessWidget {
  final String label;
  final bool isLoading;
  final VoidCallback onPressed;

  const AuthPrimaryButton({
    super.key,
    required this.label,
    required this.isLoading,
    required this.onPressed,
  });

  @override
  Widget build(BuildContext context) {
    final colors = context.colors;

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
