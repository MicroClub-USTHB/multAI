import 'dart:ui';

import 'package:flutter/material.dart';

import '../../../../../../core/constants/app_icons.dart';
import '../../../../../../core/theme/app_palette.dart';
import '../../../../../../core/theme/app_theme_metrics.dart';
import '../../../../../../core/theme/app_theme_text_styles.dart';
import '../../../../../../core/widgets/app_svg_icon.dart';
import '../../../../../../l10n/app_localizations.dart';

/// Masks an email address for display in OTP confirmation modals
/// (e.g. `john.doe@gmail.com` -> `jo***@gmail.com`).
String maskEmail(String email) {
  final trimmed = email.trim();
  final atIndex = trimmed.indexOf('@');
  if (atIndex <= 0 || atIndex == trimmed.length - 1) return trimmed;
  final local = trimmed.substring(0, atIndex);
  final domain = trimmed.substring(atIndex);
  final visibleLength = local.length <= 2 ? 1 : 2;
  return '${local.substring(0, visibleLength)}***$domain';
}

/// Shows the Figma `OTP Screen -Confirmation-` modal over a blurred scrim.
/// Returns `true` when the user taps **Resend**, `false` on **Cancel**.
Future<bool?> showResendOtpConfirmDialog(
  BuildContext context, {
  required String email,
}) {
  final l10n = AppLocalizations.of(context);
  final colors = context.colors;

  return _showBlurredOtpDialog<bool>(
    context: context,
    iconPath: AppIcons.send,
    iconColor: colors.mutedForeground,
    title: l10n?.resendCodeQuestion ?? 'Resend code?',
    body: RichText(
      text: TextSpan(
        style: AppThemeTextStyles.paragraphSmRegular(
          color: colors.mutedForeground,
        ),
        children: [
          TextSpan(
            text:
                l10n?.resendCodeModalPrefix ??
                "We'll send a new 6-digit verification code to ",
          ),
          TextSpan(
            text: maskEmail(email),
            style: AppThemeTextStyles.paragraphSmSemiBold(
              color: colors.primaryText,
            ),
          ),
          TextSpan(
            text:
                l10n?.resendCodeModalSuffix ??
                '.\nYour previous code may no longer work.',
          ),
        ],
      ),
    ),
    secondaryLabel: l10n?.cancel ?? 'Cancel',
    onSecondaryPressed: (dialogContext) =>
        Navigator.of(dialogContext).pop(false),
    primaryLabel: l10n?.resendAction ?? 'Resend',
    onPrimaryPressed: (dialogContext) => Navigator.of(dialogContext).pop(true),
  );
}

/// Shows the Figma `OTP Screen -Resend Success-` modal over a blurred scrim.
Future<void> showResendOtpSuccessDialog(BuildContext context) {
  final l10n = AppLocalizations.of(context);
  final colors = context.colors;

  return _showBlurredOtpDialog<void>(
    context: context,
    iconPath: AppIcons.checkCircle,
    iconColor: colors.success,
    title: l10n?.codeSentTitle ?? 'Code sent',
    body: Text(
      l10n?.codeSentBody ??
          'A new verification code has been sent to your email address.',
      style: AppThemeTextStyles.paragraphSmRegular(
        color: colors.mutedForeground,
      ),
    ),
    primaryLabel: l10n?.continueAction ?? 'Continue',
    onPrimaryPressed: (dialogContext) => Navigator.of(dialogContext).pop(),
  );
}

/// Shows the Figma `OTP Screen -Resend Error-` modal over a blurred scrim.
/// Returns `true` when the user taps **Try again**, `false` on **Cancel**.
Future<bool?> showResendOtpErrorDialog(BuildContext context) {
  final l10n = AppLocalizations.of(context);
  final colors = context.colors;

  return _showBlurredOtpDialog<bool>(
    context: context,
    iconPath: AppIcons.alertCircle,
    iconColor: colors.error,
    title: l10n?.couldntSendCodeTitle ?? "Couldn't send code",
    body: Text(
      l10n?.couldntSendCodeBody ??
          "We couldn't send a new verification code to your email address. Please try again.",
      style: AppThemeTextStyles.paragraphSmRegular(
        color: colors.mutedForeground,
      ),
    ),
    secondaryLabel: l10n?.cancel ?? 'Cancel',
    onSecondaryPressed: (dialogContext) =>
        Navigator.of(dialogContext).pop(false),
    primaryLabel: l10n?.tryAgain ?? 'Try again',
    onPrimaryPressed: (dialogContext) => Navigator.of(dialogContext).pop(true),
  );
}

Future<T?> _showBlurredOtpDialog<T>({
  required BuildContext context,
  required String iconPath,
  required Color iconColor,
  required String title,
  required Widget body,
  required String primaryLabel,
  required void Function(BuildContext dialogContext) onPrimaryPressed,
  String? secondaryLabel,
  void Function(BuildContext dialogContext)? onSecondaryPressed,
}) {
  final colors = context.colors;

  return showGeneralDialog<T>(
    context: context,
    barrierDismissible: true,
    barrierLabel: MaterialLocalizations.of(context).modalBarrierDismissLabel,
    barrierColor: colors.modalScrim,
    transitionDuration: AppThemeMetrics.durationFast,
    pageBuilder: (dialogContext, _, _) {
      return SafeArea(
        child: Center(
          child: Padding(
            padding: const EdgeInsets.symmetric(
              horizontal: AppThemeMetrics.spacingLg,
            ),
            child: ConstrainedBox(
              constraints: const BoxConstraints(
                maxWidth: AppThemeMetrics.authFormMaxWidth,
              ),
              child: _OtpAlertCard(
                iconPath: iconPath,
                iconColor: iconColor,
                title: title,
                body: body,
                primaryLabel: primaryLabel,
                onPrimaryPressed: () => onPrimaryPressed(dialogContext),
                secondaryLabel: secondaryLabel,
                onSecondaryPressed: onSecondaryPressed == null
                    ? null
                    : () => onSecondaryPressed(dialogContext),
              ),
            ),
          ),
        ),
      );
    },
    transitionBuilder: (_, animation, _, child) {
      final curved = CurvedAnimation(
        parent: animation,
        curve: AppThemeMetrics.curveEmphasized,
      );
      return BackdropFilter(
        filter: ImageFilter.blur(
          sigmaX: AppThemeMetrics.backdropBlurLg,
          sigmaY: AppThemeMetrics.backdropBlurLg,
        ),
        child: FadeTransition(opacity: curved, child: child),
      );
    },
  );
}

class _OtpAlertCard extends StatelessWidget {
  final String iconPath;
  final Color iconColor;
  final String title;
  final Widget body;
  final String primaryLabel;
  final VoidCallback onPrimaryPressed;
  final String? secondaryLabel;
  final VoidCallback? onSecondaryPressed;

  const _OtpAlertCard({
    required this.iconPath,
    required this.iconColor,
    required this.title,
    required this.body,
    required this.primaryLabel,
    required this.onPrimaryPressed,
    this.secondaryLabel,
    this.onSecondaryPressed,
  });

  @override
  Widget build(BuildContext context) {
    final colors = context.colors;

    return DecoratedBox(
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(AppThemeMetrics.radiusLg),
        boxShadow: AppThemeMetrics.shadowSm,
      ),
      child: Material(
        color: colors.card,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(AppThemeMetrics.radiusLg),
          side: BorderSide(
            color: colors.border,
            width: AppThemeMetrics.borderThin,
          ),
        ),
        clipBehavior: Clip.antiAlias,
        child: Padding(
          padding: const EdgeInsets.all(AppThemeMetrics.spacingLg),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Row(
                crossAxisAlignment: CrossAxisAlignment.center,
                children: [
                  AppSvgIcon(
                    iconPath,
                    size: AppThemeMetrics.iconLg,
                    color: iconColor,
                  ),
                  const SizedBox(width: AppThemeMetrics.spacingSmMd),
                  Expanded(
                    child: Text(
                      title,
                      style: AppThemeTextStyles.textLgBold(
                        color: colors.primaryText,
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: AppThemeMetrics.spacingSm),
              body,
              const SizedBox(height: AppThemeMetrics.spacingMd),
              Row(
                children: [
                  if (secondaryLabel != null) ...[
                    Expanded(
                      child: SizedBox(
                        height: AppThemeMetrics.buttonHeightSm,
                        child: ElevatedButton(
                          onPressed: onSecondaryPressed,
                          style: ElevatedButton.styleFrom(
                            backgroundColor: colors.secondary,
                            foregroundColor: colors.secondaryForeground,
                            elevation: AppThemeMetrics.elevationNone,
                            minimumSize: const Size.fromHeight(
                              AppThemeMetrics.buttonHeightSm,
                            ),
                            padding: const EdgeInsets.symmetric(
                              horizontal: AppThemeMetrics.spacingSmMd,
                            ),
                            side: BorderSide(
                              color: colors.border,
                              width: AppThemeMetrics.borderThin,
                            ),
                            shape: RoundedRectangleBorder(
                              borderRadius: BorderRadius.circular(
                                AppThemeMetrics.radiusMd,
                              ),
                            ),
                          ),
                          child: Text(
                            secondaryLabel!,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: AppThemeTextStyles.paragraphSmMedium(
                              color: colors.secondaryForeground,
                            ),
                          ),
                        ),
                      ),
                    ),
                    const SizedBox(width: AppThemeMetrics.spacingSm),
                  ],
                  Expanded(
                    child: SizedBox(
                      height: AppThemeMetrics.buttonHeightSm,
                      child: ElevatedButton(
                        onPressed: onPrimaryPressed,
                        style: ElevatedButton.styleFrom(
                          backgroundColor: colors.button,
                          foregroundColor: colors.onPrimary,
                          elevation: AppThemeMetrics.elevationNone,
                          minimumSize: const Size.fromHeight(
                            AppThemeMetrics.buttonHeightSm,
                          ),
                          padding: const EdgeInsets.symmetric(
                            horizontal: AppThemeMetrics.spacingSmMd,
                          ),
                          shape: RoundedRectangleBorder(
                            borderRadius: BorderRadius.circular(
                              AppThemeMetrics.radiusMd,
                            ),
                          ),
                        ),
                        child: Text(
                          primaryLabel,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: AppThemeTextStyles.paragraphSmMedium(
                            color: colors.onPrimary,
                          ),
                        ),
                      ),
                    ),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}
