import 'package:flutter/material.dart';

import '../../../../../../l10n/app_localizations.dart';
import '../../../widgets/auth_primary_button.dart';

class SignInButton extends StatelessWidget {
  final bool isLoading;
  final VoidCallback onPressed;

  const SignInButton({
    super.key,
    required this.isLoading,
    required this.onPressed,
  });

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);

    return AuthPrimaryButton(
      label: l10n?.logIn ?? 'Log in',
      isLoading: isLoading,
      onPressed: onPressed,
    );
  }
}
