import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:go_router/go_router.dart';
import 'package:lucide_icons_flutter/lucide_icons.dart';

import '../../../../../core/design/components.dart';
import '../../../../../core/design/mascot.dart';
import '../../../../../core/router/app_routes.dart';
import '../../../../../di/injection_container.dart';
import '../../../../../l10n/app_localizations.dart';
import '../../../../account/presentation/bloc/account_bloc.dart';
import '../../../../events/presentation/bloc/events_bloc.dart';
import '../../../../gallery/presentation/bloc/gallery_bloc.dart';
import '../../../../member/data/member_api.dart';
import '../../../../notifications/presentation/bloc/notifications_bloc.dart';
import '../../blocs/auth_bloc.dart';
import '../../widgets/auth_kit.dart';

/// Figma ui / Signup: the mascot, "Join the album", Full Name, Email,
/// Password (with the strength bars) and Confirm password, then the e-mailed
/// code (Figma OTP screens). The register endpoint has no name, so the name
/// is saved with PATCH /me/profile right after the account is created.
class RegisterPage extends StatefulWidget {
  const RegisterPage({super.key});

  @override
  State<RegisterPage> createState() => _RegisterPageState();
}

class _RegisterPageState extends State<RegisterPage> {
  final _name = TextEditingController();
  final _email = TextEditingController();
  final _password = TextEditingController();
  final _confirm = TextEditingController();
  final _focus = {for (final k in ['name', 'email', 'password', 'confirm']) k: FocusNode()};
  Map<String, String?> _errors = {};
  bool _otpStep = false;
  bool _failed = false;
  String? _otpError;
  String? _pendingToken;

  @override
  void initState() {
    super.initState();
    for (final f in _focus.values) {
      f.addListener(() => setState(() {}));
    }
    _password.addListener(() => setState(() {}));
  }

  @override
  void dispose() {
    for (final c in [_name, _email, _password, _confirm]) {
      c.dispose();
    }
    for (final f in _focus.values) {
      f.dispose();
    }
    super.dispose();
  }

  MascotMood get _mood {
    if (_focus['password']!.hasFocus || _focus['confirm']!.hasFocus) return MascotMood.up;
    if (_focus['name']!.hasFocus || _focus['email']!.hasFocus) return MascotMood.down;
    return _failed ? MascotMood.sad : MascotMood.idle;
  }

  void _resetUserScopedBlocs() {
    context.read<AccountBloc>().add(ResetAccountData());
    context.read<EventsBloc>().add(ResetEvents());
    context.read<GalleryBloc>().add(ResetGallery());
    context.read<NotificationBloc>().add(ResetNotifications());
  }

  void _submit() {
    final errors = {
      'name': _name.text.trim().isEmpty ? 'Please enter your name' : null,
      'email': validateEmail(_email.text.trim()),
      'password': validateNewPassword(_password.text),
      'confirm': validateConfirm(_confirm.text, _password.text),
    };
    setState(() {
      _errors = errors;
      _failed = errors.values.any((e) => e != null);
    });
    if (_failed) return;
    FocusScope.of(context).unfocus();
    context.read<AuthBloc>().add(SendOtpRequested(email: _email.text.trim(), password: _password.text));
  }

  void _verify(String code) {
    setState(() => _otpError = null);
    context.read<AuthBloc>().add(VerifyOtpRequested(email: _email.text.trim(), password: _password.text, otp: code));
  }

  Future<void> _resend() async {
    final bloc = context.read<AuthBloc>();
    final token = _pendingToken;
    if (token == null) throw StateError('no pending sign-up');
    final next = bloc.stream.firstWhere((s) => s is ResendOtpSuccess || s is AuthFailure);
    bloc.add(ResendOtpRequested(pendingToken: token));
    final s = await next;
    if (s is AuthFailure) throw Exception(s.message);
    setState(() => _otpError = null);
  }

  /// Saves the Full Name once the account exists (best effort).
  Future<void> _saveName() async {
    final name = _name.text.trim();
    if (name.isEmpty) return;
    try {
      await sl<MemberApi>().updateName(name);
    } catch (_) {
      // The member can set it later on Profile.
    }
  }

  @override
  Widget build(BuildContext context) {
    return BlocConsumer<AuthBloc, AuthState>(
      listener: (context, state) async {
        if (state is AuthAuthenticated || state is AuthNeedsFaceEnrollment) {
          _resetUserScopedBlocs();
          await _saveName();
          if (!context.mounted) return;
          context.go(state is AuthAuthenticated ? AppRoutes.home : AppRoutes.faceEnrollment);
        } else if (state is AuthOtpSent) {
          setState(() => (_otpStep = true, _pendingToken = state.pendingToken, _otpError = null));
        } else if (state is ResendOtpSuccess) {
          _pendingToken = state.pendingToken;
        } else if (state is AuthFailure) {
          if (_otpStep) {
            setState(() => _otpError = state.message.isEmpty ? 'Incorrect code. Please try again.' : state.message);
          } else {
            setState(() => _failed = true);
            showMToast(context, state.message, error: true);
          }
        }
      },
      builder: (context, state) {
        final loading = state is AuthLoading;
        if (_otpStep) {
          return OtpStep(
            email: _email.text.trim(),
            loading: loading,
            error: _otpError,
            onVerify: _verify,
            onResend: _resend,
            onBack: () {
              context.read<AuthBloc>().add(ResetAuth());
              setState(() => (_otpStep = false, _otpError = null));
            },
          );
        }
        return RegisterView(
          name: _name,
          email: _email,
          password: _password,
          confirm: _confirm,
          focus: _focus,
          errors: _errors,
          mood: _mood,
          loading: loading,
          onSubmit: _submit,
          onLogin: () => context.go(AppRoutes.login),
        );
      },
    );
  }
}

/// The sign-up form alone (golden tests render it).
class RegisterView extends StatelessWidget {
  const RegisterView({
    super.key,
    required this.name,
    required this.email,
    required this.password,
    required this.confirm,
    this.focus = const {},
    this.errors = const {},
    this.mood = MascotMood.idle,
    this.loading = false,
    required this.onSubmit,
    required this.onLogin,
  });

  final TextEditingController name;
  final TextEditingController email;
  final TextEditingController password;
  final TextEditingController confirm;
  final Map<String, FocusNode> focus;
  final Map<String, String?> errors;
  final MascotMood mood;
  final bool loading;
  final VoidCallback onSubmit;
  final VoidCallback onLogin;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return AuthScaffold(
      title: l10n?.joinTheAlbum ?? 'Join the album',
      subtitle: l10n?.authSubtitle ?? 'Your memories are just a click away',
      mood: mood,
      gap: 40,
      child: AutofillGroup(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            MInput(
              label: l10n?.fullNameLabel ?? 'Full Name',
              hint: l10n?.yourName ?? 'Your name',
              icon: LucideIcons.userRound,
              controller: name,
              focusNode: focus['name'],
              error: errors['name'],
              textCapitalization: TextCapitalization.words,
              textInputAction: TextInputAction.next,
              autofillHints: const [AutofillHints.name],
            ),
            const SizedBox(height: 16),
            MInput(
              label: l10n?.emailLabel ?? 'Email',
              hint: l10n?.emailHint ?? 'you@example.com',
              icon: LucideIcons.mail,
              controller: email,
              focusNode: focus['email'],
              error: errors['email'],
              keyboardType: TextInputType.emailAddress,
              textInputAction: TextInputAction.next,
              autofillHints: const [AutofillHints.email],
            ),
            const SizedBox(height: 16),
            MInput(
              label: l10n?.passwordLabel ?? 'Password',
              hint: l10n?.passwordHint ?? 'enter your password',
              controller: password,
              focusNode: focus['password'],
              error: errors['password'],
              obscure: true,
              textInputAction: TextInputAction.next,
              autofillHints: const [AutofillHints.newPassword],
            ),
            PasswordStrength(value: password.text),
            const SizedBox(height: 16),
            MInput(
              label: l10n?.confirmPasswordLabel ?? 'Confirm password',
              hint: l10n?.confirmPasswordHint ?? 're-enter the same password',
              controller: confirm,
              focusNode: focus['confirm'],
              error: errors['confirm'],
              obscure: true,
              textInputAction: TextInputAction.done,
              onSubmitted: (_) => onSubmit(),
              autofillHints: const [AutofillHints.newPassword],
            ),
            const SizedBox(height: 24),
            MButton(label: l10n?.signUpAction ?? 'Sign up', loading: loading, onPressed: onSubmit),
            const SizedBox(height: 4),
            AuthFooterLink(
              text: (l10n?.alreadyHaveAccount ?? 'Already have an account?').trimRight(),
              link: l10n?.logIn ?? 'Log in',
              onTap: onLogin,
            ),
          ],
        ),
      ),
    );
  }
}
