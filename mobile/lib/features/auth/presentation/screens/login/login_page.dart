import 'package:flutter/gestures.dart';
import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:go_router/go_router.dart';
import 'package:lucide_icons_flutter/lucide_icons.dart';
import 'package:multai_mobile/core/design/components.dart';
import 'package:multai_mobile/core/design/mascot.dart';
import 'package:multai_mobile/core/design/tokens.dart';
import 'package:multai_mobile/core/router/app_routes.dart';
import 'package:multai_mobile/features/account/presentation/bloc/account_bloc.dart';
import 'package:multai_mobile/features/events/presentation/bloc/events_bloc.dart';
import 'package:multai_mobile/features/gallery/presentation/bloc/gallery_bloc.dart';
import 'package:multai_mobile/features/notifications/presentation/bloc/notifications_bloc.dart';
import 'package:multai_mobile/l10n/app_localizations.dart';

import '../../../../../core/extensions/context_extensions.dart';
import '../../../../../core/extensions/snackbar_extensions.dart';
import '../../blocs/auth_bloc.dart';

/// Figma ui / Login (36:6329): the mascot, "Welcome Back", e-mail and password
/// in a 375 px column, "Log in", then "Don’t have an account? Sign Up".
/// The mascot looks down at the e-mail, away from the password, and is sad
/// after an error.
class LoginPage extends StatefulWidget {
  const LoginPage({super.key});

  @override
  State<LoginPage> createState() => _LoginPageState();
}

class _LoginPageState extends State<LoginPage> {
  final _email = TextEditingController();
  final _password = TextEditingController();
  final _emailFocus = FocusNode();
  final _passwordFocus = FocusNode();
  String? _emailError;
  String? _passwordError;
  bool _failed = false;

  @override
  void initState() {
    super.initState();
    _emailFocus.addListener(() => setState(() {}));
    _passwordFocus.addListener(() => setState(() {}));
  }

  @override
  void dispose() {
    _email.dispose();
    _password.dispose();
    _emailFocus.dispose();
    _passwordFocus.dispose();
    super.dispose();
  }

  /// Clears data belonging to the previous session from the app-level blocs,
  /// which otherwise survive sign-out and would show the old account's
  /// events/gallery/notifications to the newly signed-in user.
  void _resetUserScopedBlocs() {
    context.read<AccountBloc>().add(ResetAccountData());
    context.read<EventsBloc>().add(ResetEvents());
    context.read<GalleryBloc>().add(ResetGallery());
    context.read<NotificationBloc>().add(ResetNotifications());
  }

  void _submit() {
    final email = _email.text.trim();
    setState(() {
      _emailError = RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$').hasMatch(email) ? null : 'Enter a valid e-mail.';
      _passwordError = _password.text.isEmpty ? 'Enter your password.' : null;
      _failed = _emailError != null || _passwordError != null;
    });
    if (_failed) return;
    context.unfocus();
    context.read<AuthBloc>().add(LoginRequested(email: email, password: _password.text));
  }

  MascotMood get _mood {
    if (_passwordFocus.hasFocus) return MascotMood.up;
    if (_emailFocus.hasFocus) return MascotMood.down;
    return _failed ? MascotMood.sad : MascotMood.idle;
  }

  @override
  Widget build(BuildContext context) {
    return BlocConsumer<AuthBloc, AuthState>(
      listener: (context, state) {
        if (state is AuthAuthenticated) {
          _resetUserScopedBlocs();
          context.go(AppRoutes.home);
        } else if (state is AuthNeedsFaceEnrollment) {
          _resetUserScopedBlocs();
          context.go(AppRoutes.faceEnrollment);
        }
        if (state is AuthFailure) {
          setState(() => _failed = true);
          context.showErrorSnackBar(state.message);
        }
      },
      builder: (context, state) => LoginView(
        email: _email,
        password: _password,
        emailFocus: _emailFocus,
        passwordFocus: _passwordFocus,
        emailError: _emailError,
        passwordError: _passwordError,
        mood: _mood,
        loading: state is AuthLoading,
        onSubmit: _submit,
        onSignUp: () => context.go(AppRoutes.register),
        onForgotPassword: () => context.push(AppRoutes.forgotPassword, extra: _email.text.trim()),
      ),
    );
  }
}

/// The login layout alone (no bloc), so it can be rendered in golden tests.
class LoginView extends StatelessWidget {
  const LoginView({
    super.key,
    required this.email,
    required this.password,
    this.emailFocus,
    this.passwordFocus,
    this.emailError,
    this.passwordError,
    this.mood = MascotMood.idle,
    this.loading = false,
    required this.onSubmit,
    required this.onSignUp,
    required this.onForgotPassword,
  });

  final TextEditingController email;
  final TextEditingController password;
  final FocusNode? emailFocus;
  final FocusNode? passwordFocus;
  final String? emailError;
  final String? passwordError;
  final MascotMood mood;
  final bool loading;
  final VoidCallback onSubmit;
  final VoidCallback onSignUp;
  final VoidCallback onForgotPassword;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return Scaffold(
      backgroundColor: context.m.background,
      body: SafeArea(
        child: Align(
          alignment: Alignment.topCenter,
          child: SingleChildScrollView(
            keyboardDismissBehavior: ScrollViewKeyboardDismissBehavior.onDrag,
            padding: const EdgeInsets.fromLTRB(27, 68, 27, 24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 375),
              child: AutofillGroup(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Center(child: Mascot(mood: mood)),
                    const SizedBox(height: 68),
                    Text(l10n?.welcomeBack ?? 'Welcome Back', textAlign: TextAlign.center, style: MText.hSmSemibold.copyWith(color: context.m.primary)),
                    const SizedBox(height: 8),
                    Text(l10n?.authSubtitle ?? 'Your memories are just a click away', textAlign: TextAlign.center, style: MText.mdMedium),
                    const SizedBox(height: 32),
                    MInput(
                      label: l10n?.emailLabel ?? 'Email',
                      hint: l10n?.emailHint ?? 'you@example.com',
                      icon: LucideIcons.mail,
                      controller: email,
                      focusNode: emailFocus,
                      error: emailError,
                      keyboardType: TextInputType.emailAddress,
                      textInputAction: TextInputAction.next,
                      autofillHints: const [AutofillHints.email],
                    ),
                    const SizedBox(height: 16),
                    MInput(
                      label: l10n?.passwordLabel ?? 'Password',
                      hint: l10n?.passwordHint ?? 'enter your password',
                      controller: password,
                      focusNode: passwordFocus,
                      error: passwordError,
                      obscure: true,
                      textInputAction: TextInputAction.done,
                      onSubmitted: (_) => onSubmit(),
                      autofillHints: const [AutofillHints.password],
                    ),
                    Align(
                      alignment: AlignmentDirectional.centerEnd,
                      child: TextButton(
                        onPressed: onForgotPassword,
                        style: TextButton.styleFrom(padding: const EdgeInsets.symmetric(vertical: 8), minimumSize: Size.zero),
                        child: Text(l10n?.forgotPasswordLink ?? 'Forgot password?', style: MText.smMedium.copyWith(color: context.m.accentForeground)),
                      ),
                    ),
                    const SizedBox(height: 4),
                    MButton(label: l10n?.logIn ?? 'Log in', loading: loading, onPressed: onSubmit),
                    const SizedBox(height: 4),
                    Text.rich(
                      TextSpan(
                        style: MText.jakarta(14, 38, FontWeight.w500).copyWith(color: context.m.mutedForeground),
                        children: [
                          TextSpan(text: l10n?.dontHaveAccount ?? 'Don’t have an account? '),
                          TextSpan(
                            text: l10n?.signUp ?? 'Sign Up',
                            style: TextStyle(color: context.m.accentForeground),
                            recognizer: TapGestureRecognizer()..onTap = onSignUp,
                          ),
                        ],
                      ),
                      textAlign: TextAlign.center,
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
