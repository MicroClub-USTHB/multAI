import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import 'package:multai_mobile/core/constants/app_icons.dart';
import 'package:multai_mobile/core/extensions/context_extensions.dart';
import 'package:multai_mobile/core/router/app_routes.dart';
import 'package:multai_mobile/core/theme/app_palette.dart';
import 'package:multai_mobile/core/theme/app_theme_metrics.dart';
import 'package:multai_mobile/core/theme/app_theme_text_styles.dart';
import 'package:multai_mobile/core/validators/validators.dart';
import 'package:multai_mobile/core/widgets/app_svg_icon.dart';
import 'package:multai_mobile/l10n/app_localizations.dart';

import '../../widgets/auth_primary_button.dart';
import '../../widgets/auth_secondary_button.dart';

/// Forgot Password screen matching the Figma `Forgot Password screens` section
/// across Not Filled, Filled Valid, and Invalid Email Error states.
class ForgotPasswordScreen extends StatefulWidget {
  final Future<void> Function(String email)? onSendCode;
  final VoidCallback? onBackToLogin;
  final String? initialEmail;

  const ForgotPasswordScreen({
    super.key,
    this.onSendCode,
    this.onBackToLogin,
    this.initialEmail,
  });

  @override
  State<ForgotPasswordScreen> createState() => _ForgotPasswordScreenState();
}

class _ForgotPasswordScreenState extends State<ForgotPasswordScreen> {
  late final TextEditingController _emailController;
  final FocusNode _emailFocusNode = FocusNode();

  bool _showError = false;
  bool _isLoading = false;

  @override
  void initState() {
    super.initState();
    _emailController = TextEditingController(text: widget.initialEmail ?? '');
    _emailController.addListener(_onEmailChanged);
    _emailFocusNode.addListener(_onFocusChanged);
  }

  @override
  void dispose() {
    _emailController.removeListener(_onEmailChanged);
    _emailFocusNode.removeListener(_onFocusChanged);
    _emailController.dispose();
    _emailFocusNode.dispose();
    super.dispose();
  }

  String get _trimmedEmail => _emailController.text.trim();

  bool get _isValidEmail => AppValidators.validateEmail(_trimmedEmail) == null;

  void _onEmailChanged() {
    if (!mounted) return;
    setState(() {
      if (_trimmedEmail.isEmpty || _isValidEmail) {
        _showError = false;
      }
    });
  }

  void _onFocusChanged() {
    if (!mounted) return;
    if (!_emailFocusNode.hasFocus &&
        _trimmedEmail.isNotEmpty &&
        !_isValidEmail) {
      setState(() => _showError = true);
    }
  }

  Future<void> _onSendCodePressed() async {
    if (!_isValidEmail) {
      setState(() => _showError = _trimmedEmail.isNotEmpty);
      return;
    }

    context.unfocus();
    setState(() => _showError = false);

    if (widget.onSendCode != null) {
      setState(() => _isLoading = true);
      try {
        await widget.onSendCode!(_trimmedEmail);
      } finally {
        if (mounted) {
          setState(() => _isLoading = false);
        }
      }
      return;
    }

    final router = GoRouter.maybeOf(context);
    if (router != null) {
      router.push(AppRoutes.resetPassword, extra: _trimmedEmail);
    }
  }

  void _onBackToLoginPressed() {
    if (widget.onBackToLogin != null) {
      widget.onBackToLogin!();
      return;
    }
    final router = GoRouter.maybeOf(context);
    if (router != null) {
      router.go(AppRoutes.login);
    } else {
      Navigator.of(context).maybePop();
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
    final emailText = _trimmedEmail;
    final isValid = _isValidEmail;
    final hasError = _showError && !isValid && emailText.isNotEmpty;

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
                          l10n?.forgotPasswordTitle ?? 'Forgot password',
                          textAlign: TextAlign.center,
                          style: AppThemeTextStyles.headerSmSemiBold(
                            color: colors.primaryAccent,
                          ),
                        ),
                        const SizedBox(height: AppThemeMetrics.spacingSm),
                        Text(
                          l10n?.forgotPasswordSubtitle ??
                              'Enter your email address to receive a password reset code.',
                          textAlign: TextAlign.center,
                          style: AppThemeTextStyles.paragraphMdRegular(
                            color: colors.mutedForeground,
                          ),
                        ),
                        const SizedBox(height: AppThemeMetrics.spacingLg),

                        // Email label & input
                        Text(
                          l10n?.emailLabel ?? 'Email',
                          style: AppThemeTextStyles.paragraphMdMedium(
                            color: colors.mutedForeground,
                          ),
                        ),
                        const SizedBox(height: AppThemeMetrics.spacingXsSm),
                        TextFormField(
                          controller: _emailController,
                          focusNode: _emailFocusNode,
                          enabled: !_isLoading,
                          keyboardType: TextInputType.emailAddress,
                          textInputAction: TextInputAction.done,
                          autocorrect: false,
                          enableSuggestions: false,
                          autofillHints: const [AutofillHints.email],
                          style: AppThemeTextStyles.paragraphMdRegular(
                            color: colors.primaryText,
                          ),
                          onFieldSubmitted: (_) => _onSendCodePressed(),
                          decoration: InputDecoration(
                            hintText: l10n?.emailHint ?? 'name@example.com',
                            enabledBorder: hasError
                                ? _errorBorder(colors.error)
                                : null,
                            focusedBorder: hasError
                                ? _errorBorder(colors.error)
                                : null,
                            prefixIcon: Padding(
                              padding: const EdgeInsetsDirectional.only(
                                start: AppThemeMetrics.spacingSmMd,
                                end: AppThemeMetrics.spacingSm,
                              ),
                              child: AppSvgIcon(
                                AppIcons.mail,
                                size: AppThemeMetrics.iconSm,
                                color: emailText.isNotEmpty
                                    ? colors.primaryText
                                    : colors.mutedForeground,
                              ),
                            ),
                            prefixIconConstraints: const BoxConstraints(
                              minWidth: AppThemeMetrics.spacingXxl,
                              minHeight: AppThemeMetrics.iconSm,
                            ),
                            suffixIcon: hasError
                                ? Padding(
                                    padding: const EdgeInsetsDirectional.only(
                                      end: AppThemeMetrics.spacingSmMd,
                                    ),
                                    child: AppSvgIcon(
                                      AppIcons.alertCircle,
                                      size: AppThemeMetrics.iconSm,
                                      color: colors.error,
                                    ),
                                  )
                                : null,
                            suffixIconConstraints: const BoxConstraints(
                              minWidth: AppThemeMetrics.spacingXxl,
                              minHeight: AppThemeMetrics.iconSm,
                            ),
                          ),
                        ),
                        if (hasError) ...[
                          const SizedBox(height: AppThemeMetrics.spacingXsSm),
                          Text(
                            l10n?.invalidEmailError ??
                                'Please enter a valid email address',
                            style: AppThemeTextStyles.paragraphSmRegular(
                              color: colors.error,
                            ),
                          ),
                        ] else if (emailText.isEmpty) ...[
                          const SizedBox(height: AppThemeMetrics.spacingXsSm),
                          Text(
                            l10n?.forgotPasswordEmailHelper ??
                                "We'll send a 6-digit verification code to this email.",
                            style: AppThemeTextStyles.paragraphSmRegular(
                              color: colors.mutedForeground,
                            ),
                          ),
                        ],
                        const SizedBox(height: AppThemeMetrics.spacingXl),

                        // Primary Send code CTA
                        AuthPrimaryButton(
                          label: l10n?.sendCode ?? 'Send code',
                          isLoading: _isLoading,
                          enabled: isValid && !_isLoading,
                          onPressed: _onSendCodePressed,
                        ),
                        const SizedBox(height: AppThemeMetrics.spacingSmMd),

                        // Secondary Back to login CTA
                        AuthSecondaryButton(
                          label: l10n?.backToLogin ?? 'Back to login',
                          onPressed: _isLoading ? null : _onBackToLoginPressed,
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
