import 'package:flutter/material.dart';

import '../../../../../../core/constants/app_icons.dart';
import '../../../../../../core/theme/app_palette.dart';
import '../../../../../../core/theme/app_theme_metrics.dart';
import '../../../../../../core/theme/app_theme_text_styles.dart';
import '../../../../../../core/validators/validators.dart';
import '../../../../../../core/widgets/app_svg_icon.dart';
import '../../../../../../l10n/app_localizations.dart';
import '../../../widgets/auth_field_error.dart';

class EmailField extends StatelessWidget {
  final TextEditingController controller;
  final FocusNode? focusNode;
  final String? hintText;

  const EmailField({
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
      keyboardType: TextInputType.emailAddress,
      textInputAction: TextInputAction.next,
      autocorrect: false,
      enableSuggestions: false,
      style: AppThemeTextStyles.paragraphMdRegular(color: colors.primaryText),
      autofillHints: const [AutofillHints.email],
      decoration: InputDecoration(
        hintText: hintText ?? l10n?.emailHint ?? 'name@example.com',
        prefixIcon: Padding(
          padding: const EdgeInsetsDirectional.only(
            start: AppThemeMetrics.spacingSmMd,
            end: AppThemeMetrics.spacingSm,
          ),
          child: AppSvgIcon(
            AppIcons.mail,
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
      validator: AppValidators.validateEmail,
    );
  }
}
