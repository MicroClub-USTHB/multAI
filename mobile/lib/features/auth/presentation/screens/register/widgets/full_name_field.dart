import 'package:flutter/material.dart';

import '../../../../../../core/constants/app_icons.dart';
import '../../../../../../core/theme/app_palette.dart';
import '../../../../../../core/theme/app_theme_metrics.dart';
import '../../../../../../core/theme/app_theme_text_styles.dart';
import '../../../../../../core/widgets/app_svg_icon.dart';
import '../../../../../../l10n/app_localizations.dart';
import '../../../widgets/auth_field_error.dart';

class FullNameField extends StatelessWidget {
  final TextEditingController controller;
  final FocusNode? focusNode;
  final String? hintText;

  const FullNameField({
    super.key,
    required this.controller,
    this.focusNode,
    this.hintText,
  });

  @override
  Widget build(BuildContext context) {
    final colors = context.colors;
    final l10n = AppLocalizations.of(context);

    return TextFormField(
      controller: controller,
      focusNode: focusNode,
      keyboardType: TextInputType.name,
      textCapitalization: TextCapitalization.words,
      textInputAction: TextInputAction.next,
      maxLength: 100,
      style: AppThemeTextStyles.paragraphMdRegular(color: colors.primaryText),
      autofillHints: const [AutofillHints.name],
      decoration: InputDecoration(
        counterText: '',
        hintText: hintText ?? l10n?.fullNameHint ?? 'Enter your full name',
        prefixIcon: Padding(
          padding: const EdgeInsetsDirectional.only(
            start: AppThemeMetrics.spacingSmMd,
            end: AppThemeMetrics.spacingSm,
          ),
          child: AppSvgIcon(
            AppIcons.navProfile,
            size: AppThemeMetrics.iconSm,
            color: colors.mutedForeground,
          ),
        ),
        prefixIconConstraints: const BoxConstraints(
          minWidth: AppThemeMetrics.spacingXxl,
          minHeight: AppThemeMetrics.iconSm,
        ),
      ),
      errorBuilder: (_, errorText) => AuthFieldError(errorText: errorText),
      validator: (value) {
        if (value == null || value.trim().isEmpty) {
          return l10n?.fullNameRequired ?? 'Full name is required';
        }
        return null;
      },
    );
  }
}
