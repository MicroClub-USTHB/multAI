import 'package:flutter/material.dart';

import '../../../../core/constants/app_icons.dart';
import '../../../../core/theme/app_palette.dart';
import '../../../../core/theme/app_theme_metrics.dart';
import '../../../../core/theme/app_theme_text_styles.dart';
import '../../../../core/widgets/app_svg_icon.dart';

/// Inline validation error row styled with Figma `error` color and
/// `AppIcons.alertCircle`.
class AuthFieldError extends StatelessWidget {
  final String errorText;

  const AuthFieldError({super.key, required this.errorText});

  @override
  Widget build(BuildContext context) {
    final errorColor = context.colors.error;

    return Row(
      crossAxisAlignment: CrossAxisAlignment.center,
      children: [
        AppSvgIcon(
          AppIcons.alertCircle,
          size: AppThemeMetrics.iconXs,
          color: errorColor,
        ),
        const SizedBox(width: AppThemeMetrics.spacingXsSm),
        Expanded(
          child: Text(
            errorText,
            style: AppThemeTextStyles.paragraphXsRegular(color: errorColor),
          ),
        ),
      ],
    );
  }
}
