import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:go_router/go_router.dart';

import 'package:multai_mobile/core/extensions/context_extensions.dart';
import 'package:multai_mobile/core/extensions/snackbar_extensions.dart';
import 'package:multai_mobile/core/router/app_routes.dart';
import 'package:multai_mobile/core/theme/app_palette.dart';
import 'package:multai_mobile/core/theme/app_theme_metrics.dart';
import 'package:multai_mobile/core/theme/app_theme_text_styles.dart';
import 'package:multai_mobile/core/validators/validators.dart';
import 'package:multai_mobile/core/widgets/multiai_mascot.dart';
import 'package:multai_mobile/features/account/presentation/bloc/account_bloc.dart';
import 'package:multai_mobile/features/events/presentation/bloc/events_bloc.dart';
import 'package:multai_mobile/features/gallery/presentation/bloc/gallery_bloc.dart';
import 'package:multai_mobile/features/notifications/presentation/bloc/notifications_bloc.dart';
import 'package:multai_mobile/l10n/app_localizations.dart';

import '../../blocs/auth_bloc.dart';
import '../../widgets/auth_primary_button.dart';
import '../login/widgets/email_field.dart';
import '../login/widgets/password_field.dart';
import '../otp/otp_verification_view.dart';
import '../otp/widgets/otp_code_input.dart';
import '../otp/widgets/otp_resend_modals.dart';
import 'widgets/full_name_field.dart';

enum _OtpAction { none, verify, resend }

class RegisterPage extends StatefulWidget {
  const RegisterPage({super.key});

  @override
  State<RegisterPage> createState() => _RegisterPageState();
}

class _RegisterPageState extends State<RegisterPage> {
  final _formKey = GlobalKey<FormState>();
  final _fullNameController = TextEditingController();
  final _emailController = TextEditingController();
  final _passwordController = TextEditingController();
  final _confirmPasswordController = TextEditingController();
  final _otpController = TextEditingController();

  final _fullNameFocusNode = FocusNode();
  final _emailFocusNode = FocusNode();
  final _passwordFocusNode = FocusNode();
  final _confirmPasswordFocusNode = FocusNode();

  bool _obscurePassword = true;
  bool _obscureConfirm = true;
  bool _hasError = false;

  // OTP step state kept sticky across AuthLoading / AuthFailure / ResendOtpSuccess.
  bool _isOtpStep = false;
  bool _otpHasError = false;
  _OtpAction _pendingOtpAction = _OtpAction.none;
  String? _pendingToken;
  String _otpEmail = '';
  int _resendCooldown = 0;
  Timer? _resendTimer;

  @override
  void initState() {
    super.initState();
    _fullNameFocusNode.addListener(_onFocusChanged);
    _emailFocusNode.addListener(_onFocusChanged);
    _passwordFocusNode.addListener(_onFocusChanged);
    _confirmPasswordFocusNode.addListener(_onFocusChanged);

    final initialState = context.read<AuthBloc>().state;
    if (initialState is AuthOtpSent) {
      _isOtpStep = true;
      _pendingToken = initialState.pendingToken;
      _otpEmail = initialState.email;
    }
  }

  @override
  void dispose() {
    _resendTimer?.cancel();
    _fullNameFocusNode.removeListener(_onFocusChanged);
    _emailFocusNode.removeListener(_onFocusChanged);
    _passwordFocusNode.removeListener(_onFocusChanged);
    _confirmPasswordFocusNode.removeListener(_onFocusChanged);
    _fullNameFocusNode.dispose();
    _emailFocusNode.dispose();
    _passwordFocusNode.dispose();
    _confirmPasswordFocusNode.dispose();
    _fullNameController.dispose();
    _emailController.dispose();
    _passwordController.dispose();
    _confirmPasswordController.dispose();
    _otpController.dispose();
    super.dispose();
  }

  void _onFocusChanged() {
    if (!mounted) return;
    setState(() {
      if (_fullNameFocusNode.hasFocus ||
          _emailFocusNode.hasFocus ||
          _passwordFocusNode.hasFocus ||
          _confirmPasswordFocusNode.hasFocus) {
        _hasError = false;
      }
    });
  }

  MascotPose get _mascotPose {
    if (_hasError) return MascotPose.sad;
    if (_passwordFocusNode.hasFocus) {
      return _obscurePassword ? MascotPose.lookUp : MascotPose.lookDown;
    }
    if (_confirmPasswordFocusNode.hasFocus) {
      return _obscureConfirm ? MascotPose.lookUp : MascotPose.lookDown;
    }
    if (_fullNameFocusNode.hasFocus || _emailFocusNode.hasFocus) {
      return MascotPose.lookDown;
    }
    return MascotPose.neutral;
  }

  String get _activeOtpEmail =>
      _otpEmail.isNotEmpty ? _otpEmail : _emailController.text.trim();

  /// Clears data left over from a previous account so a freshly registered
  /// user never sees the previous session's events, photos or notifications.
  void _resetUserScopedBlocs() {
    context.read<AccountBloc>().add(ResetAccountData());
    context.read<EventsBloc>().add(ResetEvents());
    context.read<GalleryBloc>().add(ResetGallery());
    context.read<NotificationBloc>().add(ResetNotifications());
  }

  /// Persists the user's entered full name to their newly created profile once
  /// registration verification yields an authenticated session.
  void _syncInitialProfileName() {
    final fullName = _fullNameController.text.trim();
    if (fullName.isNotEmpty) {
      context.read<AccountBloc>().add(UpdateProfileRequested(name: fullName));
    }
  }

  void _startResendCooldown() {
    _resendTimer?.cancel();
    setState(() => _resendCooldown = 60);
    _resendTimer = Timer.periodic(const Duration(seconds: 1), (timer) {
      if (!mounted) {
        timer.cancel();
        return;
      }
      if (_resendCooldown <= 1) {
        timer.cancel();
        setState(() => _resendCooldown = 0);
      } else {
        setState(() => _resendCooldown -= 1);
      }
    });
  }

  void _onSendOtpPressed() {
    if (!_formKey.currentState!.validate()) {
      setState(() => _hasError = true);
      return;
    }
    setState(() => _hasError = false);
    context.unfocus();
    context.read<AuthBloc>().add(
      SendOtpRequested(
        email: _emailController.text.trim(),
        password: _passwordController.text,
      ),
    );
  }

  void _onVerifyOtpPressed() {
    final otp = _otpController.text.trim();
    if (otp.length != OtpCodeInput.codeLength) return;
    setState(() {
      _otpHasError = false;
      _pendingOtpAction = _OtpAction.verify;
    });
    context.unfocus();
    context.read<AuthBloc>().add(
      VerifyOtpRequested(
        email: _activeOtpEmail,
        password: _passwordController.text,
        otp: otp,
      ),
    );
  }

  void _onOtpTryAgainPressed() {
    _otpController.clear();
    setState(() {
      _otpHasError = false;
      _pendingOtpAction = _OtpAction.none;
    });
  }

  void _onOtpCodeChanged(String _) {
    if (_otpHasError) {
      setState(() => _otpHasError = false);
    }
  }

  void _onChangeEmailPressed() {
    _resendTimer?.cancel();
    _otpController.clear();
    setState(() {
      _isOtpStep = false;
      _otpHasError = false;
      _pendingOtpAction = _OtpAction.none;
      _resendCooldown = 0;
      _hasError = false;
    });
    context.read<AuthBloc>().add(ResetAuth());
  }

  Future<void> _onResendCodeTap() async {
    final token = _pendingToken;
    if (token == null || token.isEmpty || _resendCooldown > 0) return;

    final confirmed = await showResendOtpConfirmDialog(
      context,
      email: _activeOtpEmail,
    );
    if (!mounted || confirmed != true) return;
    _dispatchResendOtp(token);
  }

  void _dispatchResendOtp(String token) {
    setState(() => _pendingOtpAction = _OtpAction.resend);
    context.read<AuthBloc>().add(ResendOtpRequested(pendingToken: token));
  }

  Future<void> _handleResendFailure() async {
    final retry = await showResendOtpErrorDialog(context);
    if (!mounted || retry != true) return;
    final token = _pendingToken;
    if (token != null && token.isNotEmpty) {
      _dispatchResendOtp(token);
    }
  }

  @override
  Widget build(BuildContext context) {
    final colors = context.colors;

    return BlocConsumer<AuthBloc, AuthState>(
      listener: (context, state) {
        if (state is AuthAuthenticated) {
          _resetUserScopedBlocs();
          _syncInitialProfileName();
          context.go(AppRoutes.events);
        } else if (state is AuthNeedsFaceEnrollment) {
          _resetUserScopedBlocs();
          _syncInitialProfileName();
          context.go(AppRoutes.faceEnrollment);
        } else if (state is AuthOtpSent) {
          _otpController.clear();
          setState(() {
            _isOtpStep = true;
            _pendingToken = state.pendingToken;
            _otpEmail = state.email.isNotEmpty
                ? state.email
                : _emailController.text.trim();
            _otpHasError = false;
            _pendingOtpAction = _OtpAction.none;
            _hasError = false;
          });
        } else if (state is ResendOtpSuccess) {
          _otpController.clear();
          setState(() {
            _pendingToken = state.pendingToken;
            _otpHasError = false;
            _pendingOtpAction = _OtpAction.none;
          });
          _startResendCooldown();
          unawaited(showResendOtpSuccessDialog(context));
        } else if (state is AuthFailure) {
          if (_isOtpStep) {
            final wasResend = _pendingOtpAction == _OtpAction.resend;
            setState(() {
              _pendingOtpAction = _OtpAction.none;
              if (!wasResend) {
                _otpHasError = true;
              }
            });
            if (wasResend) {
              unawaited(_handleResendFailure());
            }
          } else {
            setState(() => _hasError = true);
            context.showErrorSnackBar(state.message);
          }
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
                        child: _isOtpStep
                            ? OtpVerificationView(
                                otpController: _otpController,
                                isLoading: isLoading,
                                hasError: _otpHasError,
                                resendCooldownSeconds: _resendCooldown,
                                canResend:
                                    _pendingToken != null &&
                                    _pendingToken!.isNotEmpty,
                                onVerify: _onVerifyOtpPressed,
                                onTryAgain: _onOtpTryAgainPressed,
                                onChangeEmail: _onChangeEmailPressed,
                                onResendTap: _onResendCodeTap,
                                onCodeChanged: _onOtpCodeChanged,
                              )
                            : Form(
                                key: _formKey,
                                child: Column(
                                  mainAxisSize: MainAxisSize.min,
                                  crossAxisAlignment:
                                      CrossAxisAlignment.stretch,
                                  children: [
                                    Center(
                                      child: MultiAiMascot(
                                        pose: _mascotPose,
                                        size: AppThemeMetrics.mascotSizeMd,
                                      ),
                                    ),
                                    const SizedBox(
                                      height: AppThemeMetrics.spacingXl,
                                    ),
                                    _RegisterFormContent(
                                      fullNameController: _fullNameController,
                                      fullNameFocusNode: _fullNameFocusNode,
                                      emailController: _emailController,
                                      emailFocusNode: _emailFocusNode,
                                      passwordController: _passwordController,
                                      passwordFocusNode: _passwordFocusNode,
                                      confirmPasswordController:
                                          _confirmPasswordController,
                                      confirmPasswordFocusNode:
                                          _confirmPasswordFocusNode,
                                      obscurePassword: _obscurePassword,
                                      obscureConfirm: _obscureConfirm,
                                      isLoading: isLoading,
                                      onTogglePassword: () => setState(
                                        () => _obscurePassword =
                                            !_obscurePassword,
                                      ),
                                      onToggleConfirm: () => setState(
                                        () =>
                                            _obscureConfirm = !_obscureConfirm,
                                      ),
                                      onSubmit: _onSendOtpPressed,
                                    ),
                                    const SizedBox(
                                      height: AppThemeMetrics.spacingSmMd,
                                    ),
                                    _BottomSignInLink(
                                      onTap: () => context.go(AppRoutes.login),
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

// ── Registration form (step 1) ─────────────────────────────────────────────────

class _RegisterFormContent extends StatelessWidget {
  final TextEditingController fullNameController;
  final FocusNode fullNameFocusNode;
  final TextEditingController emailController;
  final FocusNode emailFocusNode;
  final TextEditingController passwordController;
  final FocusNode passwordFocusNode;
  final TextEditingController confirmPasswordController;
  final FocusNode confirmPasswordFocusNode;
  final bool obscurePassword;
  final bool obscureConfirm;
  final bool isLoading;
  final VoidCallback onTogglePassword;
  final VoidCallback onToggleConfirm;
  final VoidCallback onSubmit;

  const _RegisterFormContent({
    required this.fullNameController,
    required this.fullNameFocusNode,
    required this.emailController,
    required this.emailFocusNode,
    required this.passwordController,
    required this.passwordFocusNode,
    required this.confirmPasswordController,
    required this.confirmPasswordFocusNode,
    required this.obscurePassword,
    required this.obscureConfirm,
    required this.isLoading,
    required this.onTogglePassword,
    required this.onToggleConfirm,
    required this.onSubmit,
  });

  @override
  Widget build(BuildContext context) {
    final colors = context.colors;
    final l10n = AppLocalizations.of(context);

    return Column(
      mainAxisSize: MainAxisSize.min,
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(
          l10n?.joinTheAlbum ?? 'Join the album',
          textAlign: TextAlign.center,
          style: AppThemeTextStyles.headerSmSemiBold(
            color: colors.primaryAccent,
          ),
        ),
        const SizedBox(height: AppThemeMetrics.spacingSm),
        Text(
          l10n?.authSubtitle ?? 'Your memories are just a click away',
          textAlign: TextAlign.center,
          style: AppThemeTextStyles.paragraphMdMedium(
            color: colors.primaryText,
          ),
        ),
        const SizedBox(height: AppThemeMetrics.spacingXl),

        // Full Name
        Text(
          l10n?.fullNameLabel ?? 'Full Name',
          style: AppThemeTextStyles.paragraphMdMedium(
            color: colors.primaryText,
          ),
        ),
        const SizedBox(height: AppThemeMetrics.spacingXsSm),
        FullNameField(
          controller: fullNameController,
          focusNode: fullNameFocusNode,
        ),
        const SizedBox(height: AppThemeMetrics.spacingMd),

        // Email
        Text(
          l10n?.emailLabel ?? 'Email',
          style: AppThemeTextStyles.paragraphMdMedium(
            color: colors.primaryText,
          ),
        ),
        const SizedBox(height: AppThemeMetrics.spacingXsSm),
        EmailField(
          controller: emailController,
          focusNode: emailFocusNode,
        ),
        const SizedBox(height: AppThemeMetrics.spacingMd),

        // Password
        Text(
          l10n?.passwordLabel ?? 'Password',
          style: AppThemeTextStyles.paragraphMdMedium(
            color: colors.primaryText,
          ),
        ),
        const SizedBox(height: AppThemeMetrics.spacingXsSm),
        PasswordField(
          controller: passwordController,
          focusNode: passwordFocusNode,
          obscure: obscurePassword,
          onToggle: onTogglePassword,
          textInputAction: TextInputAction.next,
          onSubmit: () => confirmPasswordFocusNode.requestFocus(),
          validator: AppValidators.validatePassword,
        ),
        _PasswordStrengthIndicator(controller: passwordController),
        const SizedBox(height: AppThemeMetrics.spacingMd),

        // Confirm password
        Text(
          l10n?.confirmPasswordLabel ?? 'Confirm password',
          style: AppThemeTextStyles.paragraphMdMedium(
            color: colors.primaryText,
          ),
        ),
        const SizedBox(height: AppThemeMetrics.spacingXsSm),
        PasswordField(
          controller: confirmPasswordController,
          focusNode: confirmPasswordFocusNode,
          obscure: obscureConfirm,
          onToggle: onToggleConfirm,
          textInputAction: TextInputAction.done,
          onSubmit: onSubmit,
          hintText: l10n?.confirmPasswordHint ?? 're-enter the same password',
          validator: (v) => AppValidators.validateConfirmPassword(
            v,
            password: passwordController.text,
          ),
        ),
        const SizedBox(height: AppThemeMetrics.spacingXl),

        // Primary Sign up CTA
        AuthPrimaryButton(
          label: l10n?.signUpAction ?? 'Sign up',
          isLoading: isLoading,
          onPressed: onSubmit,
        ),
      ],
    );
  }
}

// ── Password strength indicator ────────────────────────────────────────────────

class _PasswordStrengthIndicator extends StatefulWidget {
  final TextEditingController controller;
  const _PasswordStrengthIndicator({required this.controller});

  @override
  State<_PasswordStrengthIndicator> createState() =>
      _PasswordStrengthIndicatorState();
}

class _PasswordStrengthIndicatorState
    extends State<_PasswordStrengthIndicator> {
  int _strength = 0;
  bool _hasInput = false;

  @override
  void initState() {
    super.initState();
    widget.controller.addListener(_onPasswordChanged);
    _onPasswordChanged();
  }

  @override
  void didUpdateWidget(_PasswordStrengthIndicator oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.controller != widget.controller) {
      oldWidget.controller.removeListener(_onPasswordChanged);
      widget.controller.addListener(_onPasswordChanged);
      _onPasswordChanged();
    }
  }

  @override
  void dispose() {
    widget.controller.removeListener(_onPasswordChanged);
    super.dispose();
  }

  void _onPasswordChanged() {
    final p = widget.controller.text;
    final hasInput = p.isNotEmpty;
    int count = 0;
    if (p.length >= 8) count++;
    if (p.contains(RegExp(r'[A-Z]'))) count++;
    if (p.contains(RegExp(r'[a-z]'))) count++;
    if (p.contains(RegExp(r'[0-9]'))) count++;
    if (p.contains(RegExp(r'[!@#\$%^&*(),.?":{}|<>_]'))) count++;
    if (count != _strength || hasInput != _hasInput) {
      setState(() {
        _strength = count;
        _hasInput = hasInput;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    if (!_hasInput) return const SizedBox.shrink();

    final palette = context.colors;
    final strengthColors = [
      palette.error,
      palette.warning,
      palette.primaryAccent,
      palette.success,
    ];
    final activeSegments = _strength.clamp(1, 4);
    final activeColor = strengthColors[(activeSegments - 1).clamp(0, 3)];

    return Padding(
      padding: const EdgeInsets.only(top: AppThemeMetrics.spacingSm),
      child: Row(
        children: List.generate(4, (i) {
          final isActive = i < activeSegments;
          return Expanded(
            child: Padding(
              padding: EdgeInsetsDirectional.only(
                end: i < 3 ? AppThemeMetrics.spacingXs : 0,
              ),
              child: AnimatedContainer(
                duration: AppThemeMetrics.durationFast,
                curve: AppThemeMetrics.curveStandard,
                height: AppThemeMetrics.spacingXs,
                decoration: BoxDecoration(
                  color: isActive ? activeColor : palette.border,
                  borderRadius: BorderRadius.circular(
                    AppThemeMetrics.radiusPill,
                  ),
                ),
              ),
            ),
          );
        }),
      ),
    );
  }
}

// ── Bottom sign-in link ────────────────────────────────────────────────────────

class _BottomSignInLink extends StatelessWidget {
  final VoidCallback onTap;

  const _BottomSignInLink({required this.onTap});

  @override
  Widget build(BuildContext context) {
    final colors = context.colors;
    final l10n = AppLocalizations.of(context);

    return Wrap(
      alignment: WrapAlignment.center,
      crossAxisAlignment: WrapCrossAlignment.center,
      children: [
        Text(
          l10n?.alreadyHaveAccount ?? 'Already have an account? ',
          style: AppThemeTextStyles.paragraphSmMedium(
            color: colors.mutedForeground,
          ),
        ),
        GestureDetector(
          onTap: onTap,
          child: Padding(
            padding: const EdgeInsets.symmetric(
              vertical: AppThemeMetrics.spacingXs,
            ),
            child: Text(
              l10n?.logIn ?? 'Log in',
              style: AppThemeTextStyles.paragraphSmSemiBold(
                color: colors.accent,
              ),
            ),
          ),
        ),
      ],
    );
  }
}
