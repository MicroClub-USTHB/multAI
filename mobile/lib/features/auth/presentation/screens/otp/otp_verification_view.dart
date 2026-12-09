import 'package:flutter/material.dart';

import 'package:multai_mobile/core/theme/app_palette.dart';
import 'package:multai_mobile/core/theme/app_theme_metrics.dart';
import 'package:multai_mobile/core/theme/app_theme_text_styles.dart';
import 'package:multai_mobile/l10n/app_localizations.dart';

import '../../widgets/auth_primary_button.dart';
import '../../widgets/auth_secondary_button.dart';
import 'widgets/otp_code_input.dart';

/// Email Verification (OTP) view matching the Figma `OTP Screens` section
/// across Not Filled, Active, Filled, and Error states.
class OtpVerificationView extends StatefulWidget {
  final TextEditingController otpController;
  final bool isLoading;
  final bool hasError;
  final String? errorMessage;
  final int resendCooldownSeconds;
  final bool canResend;
  final VoidCallback onVerify;
  final VoidCallback onTryAgain;
  final VoidCallback onChangeEmail;
  final VoidCallback onResendTap;
  final ValueChanged<String>? onCodeChanged;

  const OtpVerificationView({
    super.key,
    required this.otpController,
    required this.isLoading,
    required this.hasError,
    this.errorMessage,
    this.resendCooldownSeconds = 0,
    this.canResend = true,
    required this.onVerify,
    required this.onTryAgain,
    required this.onChangeEmail,
    required this.onResendTap,
    this.onCodeChanged,
  });

  @override
  State<OtpVerificationView> createState() => _OtpVerificationViewState();
}

class _OtpVerificationViewState extends State<OtpVerificationView> {
  final FocusNode _otpFocusNode = FocusNode();

  @override
  void dispose() {
    _otpFocusNode.dispose();
    super.dispose();
  }

  void _handleTryAgain() {
    widget.onTryAgain();
    _otpFocusNode.requestFocus();
  }

  @override
  Widget build(BuildContext context) {
    final colors = context.colors;
    final l10n = AppLocalizations.of(context);
    final resendEnabled =
        !widget.isLoading &&
        widget.canResend &&
        widget.resendCooldownSeconds == 0;

    return ValueListenableBuilder<TextEditingValue>(
      valueListenable: widget.otpController,
      builder: (context, value, _) {
        final isFilled = value.text.trim().length == OtpCodeInput.codeLength;

        return Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(
              l10n?.verifyYourEmail ?? 'Verify your email',
              textAlign: TextAlign.center,
              style: AppThemeTextStyles.headerSmSemiBold(
                color: colors.primaryAccent,
              ),
            ),
            const SizedBox(height: AppThemeMetrics.spacingSm),
            Text(
              l10n?.otpEnterCodeSubtitle ??
                  'Please enter the 6 digit code we sent to your email',
              textAlign: TextAlign.center,
              style: AppThemeTextStyles.paragraphMdMedium(
                color: colors.mutedForeground,
              ),
            ),
            const SizedBox(height: AppThemeMetrics.spacingLg),

            if (widget.hasError) ...[
              Text(
                widget.errorMessage ??
                    l10n?.otpIncorrectCode ??
                    'Incorrect code. Please try again.',
                textAlign: TextAlign.center,
                style: AppThemeTextStyles.paragraphSmMedium(
                  color: colors.error,
                ),
              ),
              const SizedBox(height: AppThemeMetrics.spacingMd),
            ],

            OtpCodeInput(
              controller: widget.otpController,
              focusNode: _otpFocusNode,
              hasError: widget.hasError,
              enabled: !widget.isLoading,
              onChanged: widget.onCodeChanged,
            ),
            const SizedBox(height: AppThemeMetrics.spacingSm),

            // Didn't receive anything? / Resend code
            Text(
              l10n?.didntReceiveAnything ?? "Didn't receive anything?",
              textAlign: TextAlign.center,
              style: AppThemeTextStyles.paragraphSmMedium(
                color: colors.mutedForeground,
              ),
            ),
            Center(
              child: TextButton(
                onPressed: resendEnabled ? widget.onResendTap : null,
                child: Text(
                  widget.resendCooldownSeconds > 0
                      ? (l10n?.resendCodeCountdown(
                              widget.resendCooldownSeconds,
                            ) ??
                            'Resend code (${widget.resendCooldownSeconds}s)')
                      : (l10n?.resendCode ?? 'Resend code'),
                  style:
                      AppThemeTextStyles.paragraphSmSemiBold(
                        color: resendEnabled
                            ? colors.accent
                            : colors.mutedForeground,
                      ).copyWith(
                        decoration: TextDecoration.underline,
                        decorationColor: resendEnabled
                            ? colors.accent
                            : colors.mutedForeground,
                      ),
                ),
              ),
            ),
            const SizedBox(height: AppThemeMetrics.spacingLg),

            // Primary Verify / Try again button
            AuthPrimaryButton(
              label: widget.hasError
                  ? (l10n?.tryAgain ?? 'Try again')
                  : (l10n?.verify ?? 'Verify'),
              isLoading: widget.isLoading,
              enabled: widget.hasError || isFilled,
              onPressed: widget.hasError ? _handleTryAgain : widget.onVerify,
            ),
            const SizedBox(height: AppThemeMetrics.spacingSmMd),

            // Secondary Change email button
            AuthSecondaryButton(
              label: l10n?.changeEmail ?? 'Change email',
              onPressed: widget.isLoading ? null : widget.onChangeEmail,
            ),
          ],
        );
      },
    );
  }
}
