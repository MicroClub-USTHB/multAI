import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:lucide_icons_flutter/lucide_icons.dart';

import '../../../../core/design/components.dart';
import '../../../../core/design/mascot.dart';
import '../../../../core/errors/failure.dart';
import '../../../../core/router/app_routes.dart';
import '../../../../di/injection_container.dart';
import '../../../../l10n/app_localizations.dart';
import '../../../member/data/member_api.dart';
import '../widgets/auth_kit.dart';

enum _Step { email, code, password, done }

/// Forgot password (issue #142): e-mail → the 6-digit code (Figma OTP
/// screens) → a new password. Every session is signed out afterwards, so the
/// member signs in again.
class ForgotPasswordPage extends StatefulWidget {
  const ForgotPasswordPage({super.key, this.email});

  final String? email;

  @override
  State<ForgotPasswordPage> createState() => _ForgotPasswordPageState();
}

class _ForgotPasswordPageState extends State<ForgotPasswordPage> {
  late final _email = TextEditingController(text: widget.email);
  final _password = TextEditingController();
  final _confirm = TextEditingController();
  final _emailFocus = FocusNode();
  final _passwordFocus = FocusNode();
  _Step _step = _Step.email;
  bool _busy = false;
  String? _error;
  String? _emailError;
  String? _passwordError;
  String? _confirmError;
  String? _resetToken;

  MemberApi get _api => sl<MemberApi>();

  @override
  void initState() {
    super.initState();
    _emailFocus.addListener(() => setState(() {}));
    _passwordFocus.addListener(() => setState(() {}));
    _password.addListener(() => setState(() {}));
  }

  @override
  void dispose() {
    for (final c in [_email, _password, _confirm]) {
      c.dispose();
    }
    _emailFocus.dispose();
    _passwordFocus.dispose();
    super.dispose();
  }

  String _message(Object e) => switch (e) {
    RateLimitFailure() => 'Too many attempts. Wait a minute and try again.',
    NetworkFailure() => 'No connection. Check your internet and try again.',
    Failure f when f.message.isNotEmpty => f.message,
    _ => 'Something went wrong. Please try again.',
  };

  Future<void> _sendCode() async {
    final email = _email.text.trim();
    setState(() => _emailError = validateEmail(email));
    if (_emailError != null) return;
    FocusScope.of(context).unfocus();
    setState(() => (_busy = true, _error = null));
    try {
      await _api.requestPasswordCode(email);
      if (mounted) setState(() => _step = _Step.code);
    } catch (e) {
      if (mounted) setState(() => _error = _message(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _verify(String code) async {
    setState(() => (_busy = true, _error = null));
    try {
      _resetToken = await _api.verifyPasswordCode(_email.text.trim(), code);
      if (mounted) setState(() => _step = _Step.password);
    } catch (e) {
      if (mounted) setState(() => _error = e is ServerFailure ? 'Incorrect or expired code. Please try again.' : _message(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _reset() async {
    setState(() {
      _passwordError = validateNewPassword(_password.text);
      _confirmError = validateConfirm(_confirm.text, _password.text);
    });
    if (_passwordError != null || _confirmError != null) return;
    FocusScope.of(context).unfocus();
    setState(() => (_busy = true, _error = null));
    try {
      await _api.resetPassword(_resetToken!, _password.text);
      if (mounted) setState(() => _step = _Step.done);
    } catch (e) {
      if (mounted) setState(() => _error = _message(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  void _toLogin() => context.go(AppRoutes.login);

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    switch (_step) {
      case _Step.code:
        return OtpStep(
          title: l10n?.checkYourEmail ?? 'Check your email',
          email: _email.text.trim(),
          loading: _busy,
          error: _error,
          onVerify: _verify,
          onResend: () => _api.requestPasswordCode(_email.text.trim()),
          onBack: () => setState(() => (_step = _Step.email, _error = null)),
        );
      case _Step.password:
        return AuthScaffold(
          title: l10n?.createNewPasswordTitle ?? 'New password',
          subtitle: l10n?.createNewPasswordSubtitle ?? 'Choose a strong password you don’t use elsewhere',
          mood: _passwordFocus.hasFocus ? MascotMood.up : (_error != null ? MascotMood.sad : MascotMood.idle),
          onBack: () => setState(() => _step = _Step.email),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              MInput(
                label: l10n?.newPasswordLabel ?? 'New password',
                hint: l10n?.enterNewPasswordHint ?? 'enter a new password',
                controller: _password,
                focusNode: _passwordFocus,
                error: _passwordError,
                obscure: true,
                autofocus: true,
                textInputAction: TextInputAction.next,
                autofillHints: const [AutofillHints.newPassword],
              ),
              PasswordStrength(value: _password.text),
              const SizedBox(height: 16),
              MInput(
                label: l10n?.confirmPasswordLabel ?? 'Confirm password',
                hint: l10n?.confirmPasswordHint ?? 're-enter the same password',
                controller: _confirm,
                error: _confirmError,
                obscure: true,
                textInputAction: TextInputAction.done,
                onSubmitted: (_) => _reset(),
              ),
              if (_error != null) ...[const SizedBox(height: 16), MErrorAlert(message: _error!)],
              const SizedBox(height: 24),
              MButton(label: l10n?.changePasswordAction ?? 'Change password', loading: _busy, onPressed: _reset),
            ],
          ),
        );
      case _Step.done:
        return AuthScaffold(
          title: l10n?.passwordChangedTitle ?? 'Password changed',
          subtitle: l10n?.passwordChangedSubtitle ?? 'You were signed out everywhere. Log in with your new password.',
          child: MButton(label: l10n?.logIn ?? 'Log in', onPressed: _toLogin),
        );
      case _Step.email:
        return AuthScaffold(
          title: l10n?.forgotPasswordLink ?? 'Forgot password?',
          subtitle: l10n?.forgotPasswordSubtitle ?? 'Enter your email and we’ll send you a code',
          mood: _emailFocus.hasFocus ? MascotMood.down : (_error != null ? MascotMood.sad : MascotMood.idle),
          onBack: _toLogin,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              MInput(
                label: l10n?.emailLabel ?? 'Email',
                hint: l10n?.emailHint ?? 'you@example.com',
                icon: LucideIcons.mail,
                controller: _email,
                focusNode: _emailFocus,
                error: _emailError,
                keyboardType: TextInputType.emailAddress,
                textInputAction: TextInputAction.send,
                onSubmitted: (_) => _sendCode(),
                autofillHints: const [AutofillHints.email],
              ),
              if (_error != null) ...[const SizedBox(height: 16), MErrorAlert(message: _error!)],
              const SizedBox(height: 24),
              MButton(label: l10n?.sendCode ?? 'Send code', loading: _busy, onPressed: _sendCode),
              const SizedBox(height: 4),
              AuthFooterLink(text: l10n?.rememberedIt ?? 'Remembered it?', link: l10n?.logIn ?? 'Log in', onTap: _toLogin),
            ],
          ),
        );
    }
  }
}
