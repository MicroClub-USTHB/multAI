import 'dart:async';

import 'package:flutter/gestures.dart';
import 'package:flutter/material.dart';
import 'package:lucide_icons_flutter/lucide_icons.dart';

import '../../../../core/design/components.dart';
import '../../../../core/design/mascot.dart';
import '../../../../core/design/tokens.dart';
import '../../../../l10n/app_localizations.dart';

// ── Validators (the backend's password rules) ───────────────────────────────

final _email = RegExp(r'^[\w.+-]+@([\w-]+\.)+[\w-]{2,}$');
final _special = RegExp(r'''[!@#$%^&*(),.?":{}|<>_]''');

String? validateEmail(String v) {
  if (v.isEmpty) return 'Email is required';
  return _email.hasMatch(v) ? null : 'Please enter a valid email';
}

String? validateNewPassword(String v) {
  if (v.isEmpty) return 'Password is required';
  if (v.length < 8) return 'Use at least 8 characters';
  if (!RegExp('[A-Z]').hasMatch(v)) return 'Add an uppercase letter';
  if (!RegExp('[a-z]').hasMatch(v)) return 'Add a lowercase letter';
  if (!RegExp('[0-9]').hasMatch(v)) return 'Add a number';
  if (!_special.hasMatch(v)) return 'Add a special character';
  return null;
}

String? validateConfirm(String v, String password) {
  if (v.isEmpty) return 'Please confirm your password';
  return v == password ? null : 'Passwords don’t match';
}

/// Number of password rules met, 0..5.
int passwordStrength(String v) => [
  v.length >= 8,
  RegExp('[A-Z]').hasMatch(v),
  RegExp('[a-z]').hasMatch(v),
  RegExp('[0-9]').hasMatch(v),
  _special.hasMatch(v),
].where((ok) => ok).length;

/// jo***@gmail.com, as in the Figma resend dialog.
String maskEmail(String email) {
  final at = email.indexOf('@');
  if (at < 0) return email;
  return '${email.substring(0, at.clamp(0, 2))}***${email.substring(at)}';
}

// ── Layout ──────────────────────────────────────────────────────────────────

/// The sign-in pages' column: the mascot on top, a title and subtitle, then
/// the form in a 375 px column (Figma Login / Signup / OTP).
class AuthScaffold extends StatelessWidget {
  const AuthScaffold({
    super.key,
    required this.title,
    this.subtitle,
    this.subtitleSpan,
    required this.child,
    this.mood = MascotMood.idle,
    this.onBack,
    this.mascotHeight = 138,
    this.gap = 68,
  });

  final String title;
  final String? subtitle;
  final InlineSpan? subtitleSpan;
  final Widget child;
  final MascotMood mood;
  final VoidCallback? onBack;
  final double mascotHeight;
  final double gap;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    return Scaffold(
      backgroundColor: m.background,
      body: SafeArea(
        child: Stack(
          children: [
            Align(
              alignment: Alignment.topCenter,
              child: SingleChildScrollView(
                keyboardDismissBehavior: ScrollViewKeyboardDismissBehavior.onDrag,
                padding: const EdgeInsets.fromLTRB(27, 68, 27, 24),
                child: ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 375),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Center(child: Mascot(height: mascotHeight, mood: mood)),
                      SizedBox(height: gap),
                      Text(title, textAlign: TextAlign.center, style: MText.hSmSemibold.copyWith(color: m.primary)),
                      const SizedBox(height: 8),
                      if (subtitleSpan != null)
                        Text.rich(subtitleSpan!, textAlign: TextAlign.center, style: MText.mdMedium.copyWith(color: m.mutedForeground))
                      else if (subtitle != null)
                        Text(subtitle!, textAlign: TextAlign.center, style: MText.mdMedium),
                      const SizedBox(height: 32),
                      child,
                    ],
                  ),
                ),
              ),
            ),
            if (onBack != null)
              Positioned(
                left: 12,
                top: 12,
                child: IconButton(
                  onPressed: onBack,
                  tooltip: 'Back',
                  icon: Icon(LucideIcons.chevronLeft, size: 28, color: m.primary),
                ),
              ),
          ],
        ),
      ),
    );
  }
}

/// "Already have an account? Log in"-style footer line.
class AuthFooterLink extends StatelessWidget {
  const AuthFooterLink({super.key, required this.text, required this.link, required this.onTap});

  final String text;
  final String link;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    return Text.rich(
      TextSpan(
        style: MText.jakarta(14, 38, FontWeight.w500).copyWith(color: m.mutedForeground),
        children: [
          TextSpan(text: '$text '),
          TextSpan(text: link, style: TextStyle(color: m.accentForeground), recognizer: TapGestureRecognizer()..onTap = onTap),
        ],
      ),
      textAlign: TextAlign.center,
    );
  }
}

/// 4 bars filled by the number of password rules met, with a one-word label.
class PasswordStrength extends StatelessWidget {
  const PasswordStrength({super.key, required this.value});

  final String value;

  @override
  Widget build(BuildContext context) {
    if (value.isEmpty) return const SizedBox.shrink();
    final m = context.m;
    final l10n = AppLocalizations.of(context);
    final score = passwordStrength(value);
    final levels = [
      (l10n?.strengthWeak ?? 'Weak', m.destructive),
      (l10n?.strengthFair ?? 'Fair', m.warning),
      (l10n?.strengthGood ?? 'Good', m.accentForeground),
      (l10n?.strengthStrong ?? 'Strong', m.success),
    ];
    final (label, color) = levels[(score - 1).clamp(0, 3)];
    final filled = score.clamp(1, 4);
    return Padding(
      padding: const EdgeInsets.only(top: 8),
      child: Row(
        children: [
          for (var i = 0; i < 4; i++) ...[
            if (i > 0) const SizedBox(width: 4),
            Expanded(
              child: AnimatedContainer(
                duration: const Duration(milliseconds: 200),
                height: 4,
                decoration: BoxDecoration(color: i < filled ? color : m.secondary, borderRadius: BorderRadius.circular(2)),
              ),
            ),
          ],
          SizedBox(
            width: 52,
            child: Text(label, textAlign: TextAlign.right, style: MText.xs.copyWith(fontWeight: FontWeight.w500, color: m.mutedForeground)),
          ),
        ],
      ),
    );
  }
}

// ── OTP step ────────────────────────────────────────────────────────────────

/// Figma "OTP Screens": "Verify your email", six joined boxes, a resend link
/// with a 60 s cooldown (confirm → "Code sent" / "Couldn’t send code"), then
/// Verify and a secondary action. Shared by sign-up and forgot password.
class OtpStep extends StatefulWidget {
  const OtpStep({
    super.key,
    required this.email,
    required this.onVerify,
    required this.onResend,
    required this.onBack,
    this.backLabel = 'Change email',
    this.loading = false,
    this.error,
    this.title = 'Verify your email',
  });

  final String email;
  final ValueChanged<String> onVerify;

  /// Sends a new code; throws when it can't.
  final Future<void> Function() onResend;
  final VoidCallback onBack;
  final String backLabel;
  final bool loading;
  final String? error;
  final String title;

  @override
  State<OtpStep> createState() => _OtpStepState();
}

class _OtpStepState extends State<OtpStep> with SingleTickerProviderStateMixin {
  final _otp = TextEditingController();
  late final AnimationController _shake = AnimationController(vsync: this, duration: const Duration(milliseconds: 420));
  Timer? _timer;
  int _countdown = 60;

  @override
  void initState() {
    super.initState();
    _otp.addListener(() => setState(() {}));
    _startCooldown();
  }

  @override
  void didUpdateWidget(covariant OtpStep old) {
    super.didUpdateWidget(old);
    if (widget.error != null && old.error != widget.error) _shake.forward(from: 0);
  }

  @override
  void dispose() {
    _timer?.cancel();
    _otp.dispose();
    _shake.dispose();
    super.dispose();
  }

  void _startCooldown() {
    _timer?.cancel();
    setState(() => _countdown = 60);
    _timer = Timer.periodic(const Duration(seconds: 1), (t) {
      if (_countdown <= 1) t.cancel();
      if (mounted) setState(() => _countdown--);
    });
  }

  Future<void> _confirmResend() async {
    final m = context.m;
    final l10n = AppLocalizations.of(context);
    final go = await showMDialog<bool>(
      context,
      icon: LucideIcons.send,
      title: l10n?.resendCodeQuestion ?? 'Resend code?',
      body: Text.rich(
        TextSpan(
          children: [
            TextSpan(text: l10n?.resendCodeModalPrefix ?? 'We’ll send a new 6-digit verification code to '),
            TextSpan(text: maskEmail(widget.email), style: TextStyle(color: m.foreground, fontWeight: FontWeight.w500)),
            TextSpan(text: l10n?.resendCodeModalSuffix ?? '.\nYour previous code may no longer work.'),
          ],
        ),
        style: MText.sm.copyWith(color: m.mutedForeground),
      ),
      actions: (ctx) => [
        MButton(label: l10n?.cancel ?? 'Cancel', variant: MButtonVariant.secondary, size: MButtonSize.md, onPressed: () => Navigator.pop(ctx, false)),
        MButton(label: l10n?.resendAction ?? 'Resend', size: MButtonSize.md, onPressed: () => Navigator.pop(ctx, true)),
      ],
    );
    if (go != true || !mounted) return;
    try {
      await widget.onResend();
      if (!mounted) return;
      _otp.clear();
      _startCooldown();
      await showMDialog<void>(
        context,
        icon: LucideIcons.circleCheck,
        tone: MDialogTone.success,
        title: l10n?.codeSentTitle ?? 'Code sent',
        description: l10n?.codeSentBody ?? 'A new verification code has been sent to your email address.',
        actions: (ctx) => [MButton(label: l10n?.continueAction ?? 'Continue', size: MButtonSize.md, onPressed: () => Navigator.pop(ctx))],
      );
    } catch (_) {
      if (!mounted) return;
      final retry = await showMDialog<bool>(
        context,
        icon: LucideIcons.circleAlert,
        tone: MDialogTone.destructive,
        title: l10n?.couldntSendCodeTitle ?? 'Couldn’t send code',
        description: l10n?.couldntSendCodeBody ?? 'We couldn’t send a new verification code to your email address. Please try again.',
        actions: (ctx) => [
          MButton(label: l10n?.cancel ?? 'Cancel', variant: MButtonVariant.secondary, size: MButtonSize.md, onPressed: () => Navigator.pop(ctx, false)),
          MButton(label: l10n?.tryAgain ?? 'Try again', size: MButtonSize.md, onPressed: () => Navigator.pop(ctx, true)),
        ],
      );
      if (retry == true) _confirmResend();
    }
  }

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    final l10n = AppLocalizations.of(context);
    final hasError = widget.error != null;
    final resolvedTitle = widget.title == 'Verify your email'
        ? (l10n?.verifyYourEmail ?? widget.title)
        : widget.title == 'Check your email'
        ? (l10n?.checkYourEmail ?? widget.title)
        : widget.title;
    final resolvedBackLabel = widget.backLabel == 'Change email'
        ? (l10n?.changeEmail ?? widget.backLabel)
        : widget.backLabel;
    return AuthScaffold(
      title: resolvedTitle,
      mood: hasError ? MascotMood.sad : MascotMood.down,
      subtitleSpan: TextSpan(
        style: MText.jakarta(16, 24, FontWeight.w500),
        children: [
          TextSpan(text: l10n?.otpSentSubtitle ?? 'Please enter the 6 digit code we sent to '),
          TextSpan(text: widget.email, style: TextStyle(color: m.foreground)),
        ],
      ),
      onBack: widget.onBack,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          AnimatedSize(
            duration: const Duration(milliseconds: 150),
            child: hasError
                ? Padding(
                    padding: const EdgeInsets.only(bottom: 15),
                    child: Text(
                      widget.error!,
                      textAlign: TextAlign.center,
                      style: MText.jakarta(14, 20, FontWeight.w500).copyWith(color: m.destructive),
                    ),
                  )
                : const SizedBox(width: double.infinity),
          ),
          AnimatedBuilder(
            animation: _shake,
            builder: (context, child) {
              final t = _shake.value;
              final dx = t == 0 || t == 1 ? 0.0 : 8 * (1 - t) * (t * 10 % 2 < 1 ? 1 : -1);
              return Transform.translate(offset: Offset(dx, 0), child: child);
            },
            child: MOtpField(controller: _otp, error: hasError, onCompleted: widget.loading ? null : widget.onVerify),
          ),
          const SizedBox(height: 15),
          Text(l10n?.didntReceiveAnything ?? 'Didn’t receive anything ?', textAlign: TextAlign.center, style: MText.jakarta(14, 30, FontWeight.w500).copyWith(color: m.mutedForeground)),
          Center(
            child: GestureDetector(
              onTap: _countdown > 0 ? null : _confirmResend,
              child: Text(
                _countdown > 0
                    ? (l10n?.resendCodeInSeconds(_countdown) ?? 'Resend code in ${_countdown}s')
                    : (l10n?.resendCode ?? 'Resend code'),
                style: MText.jakarta(14, 30, FontWeight.w700).copyWith(
                  color: m.accentForeground.withValues(alpha: _countdown > 0 ? .6 : 1),
                  decoration: _countdown > 0 ? null : TextDecoration.underline,
                  decorationColor: m.accentForeground,
                ),
              ),
            ),
          ),
          const SizedBox(height: 24),
          MButton(
            label: hasError ? (l10n?.tryAgain ?? 'Try again') : (l10n?.verify ?? 'Verify'),
            loading: widget.loading,
            onPressed: _otp.text.length == 6 ? () => widget.onVerify(_otp.text) : null,
          ),
          const SizedBox(height: 10),
          MButton(label: resolvedBackLabel, variant: MButtonVariant.secondary, onPressed: widget.onBack),
        ],
      ),
    );
  }
}
