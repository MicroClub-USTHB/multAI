import 'package:flutter/material.dart';

import '../../../../../../core/constants/app_icons.dart';
import '../../../../../../core/theme/app_palette.dart';
import '../../../../../../core/theme/app_theme_metrics.dart';
import '../../../../../../core/theme/app_theme_text_styles.dart';
import '../../../../../../core/validators/validators.dart';
import '../../../../../../core/widgets/app_svg_icon.dart';
import '../../../../../../l10n/app_localizations.dart';
import '../../../widgets/auth_field_error.dart';

class PasswordField extends StatelessWidget {
  final TextEditingController controller;
  final FocusNode? focusNode;
  final bool obscure;
  final VoidCallback onToggle;
  final VoidCallback onSubmit;
  final String? Function(String?)? validator;
  final String? hintText;
  final TextInputAction textInputAction;

  const PasswordField({
    super.key,
    required this.controller,
    this.focusNode,
    required this.obscure,
    required this.onToggle,
    required this.onSubmit,
    this.validator,
    this.hintText,
    this.textInputAction = TextInputAction.done,
  });

  @override
  Widget build(BuildContext context) {
    final colors = context.colors;
    final l10n = AppLocalizations.of(context);

    return TextFormField(
      controller: controller,
      focusNode: focusNode,
      obscureText: obscure,
      textInputAction: textInputAction,
      autocorrect: false,
      enableSuggestions: false,
      style: AppThemeTextStyles.paragraphMdRegular(color: colors.primaryText),
      onFieldSubmitted: (_) => onSubmit(),
      decoration: InputDecoration(
        hintText: hintText ?? l10n?.passwordHint ?? 'enter your password',
        suffixIcon: IconButton(
          onPressed: onToggle,
          icon: AppSvgIcon(
            AppIcons.eye,
            size: AppThemeMetrics.iconXs,
            color: obscure ? colors.mutedForeground : colors.primaryAccent,
          ),
        ),
      ),
      errorBuilder: (_, errorText) => AuthFieldError(errorText: errorText),
      validator: validator ?? AppValidators.validatePassword,
    );
  }
}
