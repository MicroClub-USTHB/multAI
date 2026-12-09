import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:go_router/go_router.dart';

import 'package:multai_mobile/core/extensions/context_extensions.dart';
import 'package:multai_mobile/core/extensions/snackbar_extensions.dart';
import 'package:multai_mobile/core/router/app_routes.dart';
import 'package:multai_mobile/core/theme/app_palette.dart';
import 'package:multai_mobile/core/theme/app_theme_metrics.dart';
import 'package:multai_mobile/core/theme/app_theme_text_styles.dart';
import 'package:multai_mobile/core/widgets/multiai_mascot.dart';
import 'package:multai_mobile/features/account/presentation/bloc/account_bloc.dart';
import 'package:multai_mobile/features/events/presentation/bloc/events_bloc.dart';
import 'package:multai_mobile/features/gallery/presentation/bloc/gallery_bloc.dart';
import 'package:multai_mobile/features/notifications/presentation/bloc/notifications_bloc.dart';
import 'package:multai_mobile/l10n/app_localizations.dart';

import '../../blocs/auth_bloc.dart';
import 'widgets/email_field.dart';
import 'widgets/password_field.dart';
import 'widgets/sign_in_button.dart';

class LoginPage extends StatefulWidget {
  const LoginPage({super.key});

  @override
  State<LoginPage> createState() => _LoginPageState();
}

class _LoginPageState extends State<LoginPage> {
  final _formKey = GlobalKey<FormState>();
  final _emailController = TextEditingController();
  final _passwordController = TextEditingController();
  final _emailFocusNode = FocusNode();
  final _passwordFocusNode = FocusNode();

  bool _obscurePassword = true;
  bool _hasError = false;

  @override
  void initState() {
    super.initState();
    _emailFocusNode.addListener(_onFocusChanged);
    _passwordFocusNode.addListener(_onFocusChanged);
  }

  @override
  void dispose() {
    _emailFocusNode.removeListener(_onFocusChanged);
    _passwordFocusNode.removeListener(_onFocusChanged);
    _emailFocusNode.dispose();
    _passwordFocusNode.dispose();
    _emailController.dispose();
    _passwordController.dispose();
    super.dispose();
  }

  void _onFocusChanged() {
    if (!mounted) return;
    setState(() {
      if (_emailFocusNode.hasFocus || _passwordFocusNode.hasFocus) {
        _hasError = false;
      }
    });
  }

  MascotPose get _mascotPose {
    if (_hasError) return MascotPose.sad;
    if (_passwordFocusNode.hasFocus) {
      return _obscurePassword ? MascotPose.lookUp : MascotPose.lookDown;
    }
    if (_emailFocusNode.hasFocus) return MascotPose.lookDown;
    return MascotPose.neutral;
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

  void _onSignInPressed() {
    if (!_formKey.currentState!.validate()) {
      setState(() => _hasError = true);
      return;
    }
    setState(() => _hasError = false);
    context.unfocus();
    context.read<AuthBloc>().add(
      LoginRequested(
        email: _emailController.text.trim(),
        password: _passwordController.text,
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final colors = context.colors;
    final l10n = AppLocalizations.of(context);

    return BlocConsumer<AuthBloc, AuthState>(
      listener: (context, state) {
        if (state is AuthAuthenticated) {
          _resetUserScopedBlocs();
          context.go(AppRoutes.events);
        } else if (state is AuthNeedsFaceEnrollment) {
          _resetUserScopedBlocs();
          context.go(AppRoutes.faceEnrollment);
        } else if (state is AuthFailure) {
          setState(() => _hasError = true);
          context.showErrorSnackBar(state.message);
        }
      },
      builder: (context, state) {
        final isLoading = state is AuthLoading;

        return Scaffold(
          backgroundColor: colors.background,
          body: SafeArea(
            child: LayoutBuilder(
              builder: (context, constraints) {
                return SingleChildScrollView(
                  physics: const ClampingScrollPhysics(),
                  keyboardDismissBehavior:
                      ScrollViewKeyboardDismissBehavior.onDrag,
                  padding: const EdgeInsets.symmetric(
                    horizontal: AppThemeMetrics.spacingLg,
                    vertical: AppThemeMetrics.spacingLg,
                  ),
                  child: ConstrainedBox(
                    constraints: BoxConstraints(
                      minHeight:
                          (constraints.maxHeight -
                                  AppThemeMetrics.spacingLg * 2)
                              .clamp(0.0, double.infinity),
                    ),
                    child: Center(
                      child: ConstrainedBox(
                        constraints: const BoxConstraints(
                          maxWidth: AppThemeMetrics.authFormMaxWidth,
                        ),
                        child: Form(
                          key: _formKey,
                          child: Column(
                            mainAxisSize: MainAxisSize.min,
                            crossAxisAlignment: CrossAxisAlignment.stretch,
                            children: [
                              Center(
                                child: MultiAiMascot(
                                  pose: _mascotPose,
                                  size: AppThemeMetrics.mascotSizeMd,
                                ),
                              ),
                              const SizedBox(
                                height: AppThemeMetrics.spacingXxl,
                              ),
                              Text(
                                l10n?.welcomeBack ?? 'Welcome Back',
                                textAlign: TextAlign.center,
                                style: AppThemeTextStyles.headerSmSemiBold(
                                  color: colors.primaryAccent,
                                ),
                              ),
                              const SizedBox(height: AppThemeMetrics.spacingSm),
                              Text(
                                l10n?.authSubtitle ??
                                    'Your memories are just a click away',
                                textAlign: TextAlign.center,
                                style: AppThemeTextStyles.paragraphMdMedium(
                                  color: colors.primaryText,
                                ),
                              ),
                              const SizedBox(height: AppThemeMetrics.spacingXl),

                              // Email
                              Text(
                                l10n?.emailLabel ?? 'Email',
                                style: AppThemeTextStyles.paragraphMdMedium(
                                  color: colors.primaryText,
                                ),
                              ),
                              const SizedBox(
                                height: AppThemeMetrics.spacingXsSm,
                              ),
                              EmailField(
                                controller: _emailController,
                                focusNode: _emailFocusNode,
                              ),
                              const SizedBox(height: AppThemeMetrics.spacingMd),

                              // Password
                              Text(
                                l10n?.passwordLabel ?? 'Password',
                                style: AppThemeTextStyles.paragraphMdMedium(
                                  color: colors.primaryText,
                                ),
                              ),
                              const SizedBox(
                                height: AppThemeMetrics.spacingXsSm,
                              ),
                              PasswordField(
                                controller: _passwordController,
                                focusNode: _passwordFocusNode,
                                obscure: _obscurePassword,
                                onToggle: () => setState(
                                  () => _obscurePassword = !_obscurePassword,
                                ),
                                onSubmit: _onSignInPressed,
                              ),
                              const SizedBox(height: AppThemeMetrics.spacingXl),

                              // Primary Log in CTA
                              SignInButton(
                                isLoading: isLoading,
                                onPressed: _onSignInPressed,
                              ),
                              const SizedBox(
                                height: AppThemeMetrics.spacingSmMd,
                              ),

                              // Sign Up link
                              Wrap(
                                alignment: WrapAlignment.center,
                                crossAxisAlignment: WrapCrossAlignment.center,
                                children: [
                                  Text(
                                    l10n?.dontHaveAccount ??
                                        "Don't have an account? ",
                                    style: AppThemeTextStyles.paragraphSmMedium(
                                      color: colors.mutedForeground,
                                    ),
                                  ),
                                  GestureDetector(
                                    onTap: () => context.go(AppRoutes.register),
                                    child: Padding(
                                      padding: const EdgeInsets.symmetric(
                                        vertical: AppThemeMetrics.spacingXs,
                                      ),
                                      child: Text(
                                        l10n?.signUp ?? 'Sign Up',
                                        style:
                                            AppThemeTextStyles.paragraphSmSemiBold(
                                              color: colors.accent,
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
                    ),
                  ),
                );
              },
            ),
          ),
        );
      },
    );
  }
}
