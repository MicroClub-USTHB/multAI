import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import 'package:multai_mobile/core/constants/app_icons.dart';
import 'package:multai_mobile/core/extensions/context_extensions.dart';
import 'package:multai_mobile/core/router/app_routes.dart';
import 'package:multai_mobile/core/theme/app_palette.dart';
import 'package:multai_mobile/core/theme/app_theme_metrics.dart';
import 'package:multai_mobile/core/theme/app_theme_text_styles.dart';
import 'package:multai_mobile/core/widgets/app_svg_icon.dart';
import 'package:multai_mobile/l10n/app_localizations.dart';

import '../../widgets/auth_primary_button.dart';

/// Create New Password screen matching the Figma `New Password screen` frames
/// across Not Filled, Filled, and Password Mismatch Error states.
class CreateNewPasswordScreen extends StatefulWidget {
  final Future<void> Function(String newPassword)? onResetPassword;

  const CreateNewPasswordScreen({super.key, this.onResetPassword});

  @override
  State<CreateNewPasswordScreen> createState() =>
      _CreateNewPasswordScreenState();
}

class _CreateNewPasswordScreenState extends State<CreateNewPasswordScreen> {
  final _newPasswordController = TextEditingController();
  final _confirmPasswordController = TextEditingController();
  final _confirmFocusNode = FocusNode();

  bool _obscureNew = true;
  bool _obscureConfirm = true;
  bool _lengthError = false;
  bool _mismatchError = false;
  bool _isLoading = false;

  @override
  void initState() {
    super.initState();
    _newPasswordController.addListener(_onInputChanged);
    _confirmPasswordController.addListener(_onInputChanged);
  }

  @override
  void dispose() {
    _newPasswordController.removeListener(_onInputChanged);
    _confirmPasswordController.removeListener(_onInputChanged);
    _newPasswordController.dispose();
    _confirmPasswordController.dispose();
    _confirmFocusNode.dispose();
    super.dispose();
  }

  bool get _hasValidLength {
    final len = _newPasswordController.text.length;
    return len >= 8 && len <= 16;
  }

  bool get _isFilled =>
      _newPasswordController.text.isNotEmpty &&
      _confirmPasswordController.text.isNotEmpty;

  void _onInputChanged() {
    if (!mounted) return;
    setState(() {
      if (_lengthError && _hasValidLength) {
        _lengthError = false;
      }
      if (_mismatchError &&
          _newPasswordController.text == _confirmPasswordController.text) {
        _mismatchError = false;
      }
    });
  }

  Future<void> _onResetPasswordPressed() async {
    final newPassword = _newPasswordController.text;
    final confirmPassword = _confirmPasswordController.text;
    final invalidLength = !_hasValidLength;
    final mismatch = confirmPassword != newPassword;

    if (invalidLength || mismatch) {
      setState(() {
        _lengthError = invalidLength;
        _mismatchError = mismatch;
      });
      return;
    }

    context.unfocus();
    setState(() {
      _lengthError = false;
      _mismatchError = false;
    });

    if (widget.onResetPassword != null) {
      setState(() => _isLoading = true);
      try {
        await widget.onResetPassword!(newPassword);
      } finally {
        if (mounted) {
          setState(() => _isLoading = false);
        }
      }
      return;
    }

    final router = GoRouter.maybeOf(context);
    if (router != null) {
      router.go(AppRoutes.login);
    }
  }

  OutlineInputBorder _errorBorder(Color errorColor) {
    return OutlineInputBorder(
      borderRadius: BorderRadius.circular(AppThemeMetrics.radiusMd),
      borderSide: BorderSide(
        color: errorColor,
        width: AppThemeMetrics.borderThick,
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final colors = context.colors;
    final l10n = AppLocalizations.of(context);
    final showLengthHint = _lengthError || !_hasValidLength;

    return Scaffold(
      backgroundColor: colors.background,
      body: SafeArea(
        child: LayoutBuilder(
          builder: (context, constraints) {
            return SingleChildScrollView(
              physics: const ClampingScrollPhysics(),
              keyboardDismissBehavior: ScrollViewKeyboardDismissBehavior.onDrag,
              padding: const EdgeInsets.symmetric(
                horizontal: AppThemeMetrics.spacingLg,
                vertical: AppThemeMetrics.spacingLg,
              ),
              child: ConstrainedBox(
                constraints: BoxConstraints(
                  minHeight:
                      (constraints.maxHeight - AppThemeMetrics.spacingLg * 2)
                          .clamp(0.0, double.infinity),
                ),
                child: Center(
                  child: ConstrainedBox(
                    constraints: const BoxConstraints(
                      maxWidth: AppThemeMetrics.authFormMaxWidth,
                    ),
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        Text(
                          l10n?.createNewPasswordTitle ?? 'Create new password',
                          textAlign: TextAlign.center,
                          style: AppThemeTextStyles.headerSmSemiBold(
                            color: colors.primaryAccent,
                          ),
                        ),
                        const SizedBox(height: AppThemeMetrics.spacingSm),
                        Text(
                          l10n?.createNewPasswordSubtitle ??
                              'Your new password must be different from previously used passwords',
                          textAlign: TextAlign.center,
                          style: AppThemeTextStyles.paragraphMdMedium(
                            color: colors.mutedForeground,
                          ),
                        ),
                        const SizedBox(height: AppThemeMetrics.spacingXl),

                        // New Password
                        Text(
                          l10n?.newPasswordLabel ?? 'New Password',
                          style: AppThemeTextStyles.paragraphMdMedium(
                            color: colors.primaryText,
                          ),
                        ),
                        const SizedBox(height: AppThemeMetrics.spacingXsSm),
                        TextFormField(
                          controller: _newPasswordController,
                          enabled: !_isLoading,
                          obscureText: _obscureNew,
                          textInputAction: TextInputAction.next,
                          autocorrect: false,
                          enableSuggestions: false,
                          style: AppThemeTextStyles.paragraphMdRegular(
                            color: colors.primaryText,
                          ),
                          onFieldSubmitted: (_) =>
                              _confirmFocusNode.requestFocus(),
                          decoration: InputDecoration(
                            hintText:
                                l10n?.passwordHint ?? 'enter your password',
                            enabledBorder: _lengthError
                                ? _errorBorder(colors.error)
                                : null,
                            focusedBorder: _lengthError
                                ? _errorBorder(colors.error)
                                : null,
                            suffixIcon: IconButton(
                              onPressed: () =>
                                  setState(() => _obscureNew = !_obscureNew),
                              icon: AppSvgIcon(
                                AppIcons.eye,
                                size: AppThemeMetrics.iconXs,
                                color: _lengthError
                                    ? colors.error
                                    : (_obscureNew
                                          ? colors.mutedForeground
                                          : colors.primaryAccent),
                              ),
                            ),
                          ),
                        ),
                        if (showLengthHint) ...[
                          const SizedBox(height: AppThemeMetrics.spacingXsSm),
                          Text(
                            l10n?.passwordLengthHint ??
                                'Password must have 8 to 16 characters.',
                            style: AppThemeTextStyles.paragraphSmRegular(
                              color: _lengthError
                                  ? colors.error
                                  : colors.mutedForeground,
                            ),
                          ),
                        ],
                        const SizedBox(height: AppThemeMetrics.spacingMd),

                        // Confirm password
                        Text(
                          l10n?.confirmPasswordLabel ?? 'Confirm password',
                          style: AppThemeTextStyles.paragraphMdMedium(
                            color: colors.primaryText,
                          ),
                        ),
                        const SizedBox(height: AppThemeMetrics.spacingXsSm),
                        TextFormField(
                          controller: _confirmPasswordController,
                          focusNode: _confirmFocusNode,
                          enabled: !_isLoading,
                          obscureText: _obscureConfirm,
                          textInputAction: TextInputAction.done,
                          autocorrect: false,
                          enableSuggestions: false,
                          style: AppThemeTextStyles.paragraphMdRegular(
                            color: colors.primaryText,
                          ),
                          onFieldSubmitted: (_) => _onResetPasswordPressed(),
                          decoration: InputDecoration(
                            hintText: l10n?.confirmShortHint ?? 'confirm',
                            enabledBorder: _mismatchError
                                ? _errorBorder(colors.error)
                                : null,
                            focusedBorder: _mismatchError
                                ? _errorBorder(colors.error)
                                : null,
                            suffixIcon: IconButton(
                              onPressed: () => setState(
                                () => _obscureConfirm = !_obscureConfirm,
                              ),
                              icon: AppSvgIcon(
                                AppIcons.eye,
                                size: AppThemeMetrics.iconXs,
                                color: _mismatchError
                                    ? colors.error
                                    : (_obscureConfirm
                                          ? colors.mutedForeground
                                          : colors.primaryAccent),
                              ),
                            ),
                          ),
                        ),
                        if (_mismatchError) ...[
                          const SizedBox(height: AppThemeMetrics.spacingXsSm),
                          Text(
                            l10n?.passwordsDontMatch ?? "Passwords don't match",
                            style: AppThemeTextStyles.paragraphSmRegular(
                              color: colors.error,
                            ),
                          ),
                        ],
                        const SizedBox(height: AppThemeMetrics.spacingXl),

                        // Primary Reset password CTA
                        AuthPrimaryButton(
                          label: l10n?.resetPassword ?? 'Reset password',
                          isLoading: _isLoading,
                          enabled: _isFilled && !_isLoading,
                          onPressed: _onResetPasswordPressed,
                        ),
                      ],
                    ),
                  ),
                ),
              ),
            );
          },
        ),
      ),
    );
  }
}
