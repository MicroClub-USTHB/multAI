import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:google_fonts/google_fonts.dart';

import 'package:multai_mobile/core/theme/theme.dart';
import 'package:multai_mobile/core/widgets/app_svg_icon.dart';
import 'package:multai_mobile/features/auth/presentation/screens/forgot_password/create_new_password_screen.dart';
import 'package:multai_mobile/features/auth/presentation/screens/forgot_password/forgot_password_screen.dart';
import 'package:multai_mobile/l10n/app_localizations.dart';

void main() {
  setUpAll(() {
    GoogleFonts.config.allowRuntimeFetching = false;
  });

  Widget buildApp(
    Widget home, {
    ThemeData? theme,
    Locale locale = const Locale('en'),
  }) {
    return MaterialApp(
      theme: theme ?? AppTheme.lightTheme,
      locale: locale,
      supportedLocales: AppLocalizations.supportedLocales,
      localizationsDelegates: const [
        AppLocalizations.delegate,
        GlobalMaterialLocalizations.delegate,
        GlobalWidgetsLocalizations.delegate,
        GlobalCupertinoLocalizations.delegate,
      ],
      home: home,
    );
  }

  group('ForgotPasswordScreen', () {
    testWidgets(
      'Not Filled, Invalid Email Error, and Valid Filled states behave per Figma',
      (tester) async {
        String? sentEmail;
        var backTapped = false;

        await tester.pumpWidget(
          buildApp(
            ForgotPasswordScreen(
              onSendCode: (email) async => sentEmail = email,
              onBackToLogin: () => backTapped = true,
            ),
          ),
        );
        await tester.pumpAndSettle();

        // Not Filled state
        expect(find.text('Forgot password'), findsOneWidget);
        expect(
          find.text(
            'Enter your email address to receive a password reset code.',
          ),
          findsOneWidget,
        );
        expect(find.text('Email'), findsOneWidget);
        expect(
          find.text("We'll send a 6-digit verification code to this email."),
          findsOneWidget,
        );

        final disabledBtn = tester.widget<ElevatedButton>(
          find.widgetWithText(ElevatedButton, 'Send code'),
        );
        expect(disabledBtn.onPressed, isNull);

        // Invalid email -> submit shows red alertCircle + inline error, Send code stays disabled
        await tester.enterText(find.byType(TextFormField), 'invalid-email');
        await tester.testTextInput.receiveAction(TextInputAction.done);
        await tester.pumpAndSettle();

        expect(find.text('Please enter a valid email address'), findsOneWidget);
        final alertIcons = tester
            .widgetList<AppSvgIcon>(find.byType(AppSvgIcon))
            .where((icon) => icon.assetPath == AppIcons.alertCircle);
        expect(alertIcons.length, equals(1));
        expect(
          tester
              .widget<ElevatedButton>(
                find.widgetWithText(ElevatedButton, 'Send code'),
              )
              .onPressed,
          isNull,
        );

        // Valid email -> clears error, enables Send code, and invokes callback
        await tester.enterText(
          find.byType(TextFormField),
          'olivia@example.com',
        );
        await tester.pumpAndSettle();

        expect(find.text('Please enter a valid email address'), findsNothing);
        final enabledBtn = tester.widget<ElevatedButton>(
          find.widgetWithText(ElevatedButton, 'Send code'),
        );
        expect(enabledBtn.onPressed, isNotNull);

        await tester.tap(find.text('Send code'));
        await tester.pumpAndSettle();
        expect(sentEmail, equals('olivia@example.com'));

        // Back to login secondary CTA
        await tester.tap(find.text('Back to login'));
        await tester.pumpAndSettle();
        expect(backTapped, isTrue);
      },
    );

    testWidgets(
      'renders cleanly in Dark Mode and narrow 320dp French & Arabic RTL viewports',
      (tester) async {
        tester.view.physicalSize = const Size(320, 568);
        tester.view.devicePixelRatio = 1.0;
        addTearDown(tester.view.reset);

        await tester.pumpWidget(
          buildApp(
            const ForgotPasswordScreen(),
            theme: AppTheme.darkTheme,
            locale: const Locale('fr'),
          ),
        );
        await tester.pumpAndSettle();
        expect(find.text('Mot de passe oublié'), findsOneWidget);
        expect(find.text('Envoyer le code'), findsOneWidget);
        expect(find.text('Retour à la connexion'), findsOneWidget);
        expect(tester.takeException(), isNull);

        await tester.pumpWidget(
          buildApp(
            const ForgotPasswordScreen(),
            theme: AppTheme.lightTheme,
            locale: const Locale('ar'),
          ),
        );
        await tester.pumpAndSettle();
        expect(find.text('نسيت كلمة المرور'), findsOneWidget);
        expect(find.text('إرسال الرمز'), findsOneWidget);
        expect(tester.takeException(), isNull);
      },
    );
  });

  group('CreateNewPasswordScreen', () {
    testWidgets(
      'Not Filled, visibility toggles, Mismatch error, and Valid submit behave per Figma',
      (tester) async {
        String? resetValue;

        await tester.pumpWidget(
          buildApp(
            CreateNewPasswordScreen(
              onResetPassword: (password) async => resetValue = password,
            ),
          ),
        );
        await tester.pumpAndSettle();

        // Not Filled state
        expect(find.text('Create new password'), findsOneWidget);
        expect(
          find.text(
            'Your new password must be different from previously used passwords',
          ),
          findsOneWidget,
        );
        expect(find.text('New Password'), findsOneWidget);
        expect(
          find.text('Password must have 8 to 16 characters.'),
          findsOneWidget,
        );
        expect(find.text('Confirm password'), findsOneWidget);
        expect(
          tester
              .widget<ElevatedButton>(
                find.widgetWithText(ElevatedButton, 'Reset password'),
              )
              .onPressed,
          isNull,
        );

        // Toggle password visibility on both fields
        expect(
          tester.widget<TextField>(find.byType(TextField).at(0)).obscureText,
          isTrue,
        );
        await tester.tap(find.byType(IconButton).at(0));
        await tester.pumpAndSettle();
        expect(
          tester.widget<TextField>(find.byType(TextField).at(0)).obscureText,
          isFalse,
        );

        expect(
          tester.widget<TextField>(find.byType(TextField).at(1)).obscureText,
          isTrue,
        );
        await tester.tap(find.byType(IconButton).at(1));
        await tester.pumpAndSettle();
        expect(
          tester.widget<TextField>(find.byType(TextField).at(1)).obscureText,
          isFalse,
        );

        // Mismatch error state
        await tester.enterText(
          find.byType(TextFormField).at(0),
          'Password123!',
        );
        await tester.enterText(
          find.byType(TextFormField).at(1),
          'Different123!',
        );
        await tester.pumpAndSettle();

        // Valid 8-16 length hides the helper text and enables Reset password
        expect(
          find.text('Password must have 8 to 16 characters.'),
          findsNothing,
        );
        await tester.tap(find.text('Reset password'));
        await tester.pumpAndSettle();

        expect(find.text("Passwords don't match"), findsOneWidget);
        expect(resetValue, isNull);

        // Fix confirm password -> clears error and invokes callback
        await tester.enterText(
          find.byType(TextFormField).at(1),
          'Password123!',
        );
        await tester.pumpAndSettle();
        expect(find.text("Passwords don't match"), findsNothing);

        await tester.tap(find.text('Reset password'));
        await tester.pumpAndSettle();
        expect(resetValue, equals('Password123!'));
      },
    );

    testWidgets(
      'rejects password outside 8 to 16 characters on submit',
      (tester) async {
        String? resetValue;

        await tester.pumpWidget(
          buildApp(
            CreateNewPasswordScreen(
              onResetPassword: (password) async => resetValue = password,
            ),
          ),
        );
        await tester.pumpAndSettle();

        await tester.enterText(find.byType(TextFormField).at(0), 'short');
        await tester.enterText(find.byType(TextFormField).at(1), 'short');
        await tester.pumpAndSettle();

        await tester.tap(find.text('Reset password'));
        await tester.pumpAndSettle();

        expect(
          find.text('Password must have 8 to 16 characters.'),
          findsOneWidget,
        );
        expect(resetValue, isNull);
      },
    );

    testWidgets(
      'renders cleanly in Dark Mode and narrow 320dp French & Arabic RTL viewports',
      (tester) async {
        tester.view.physicalSize = const Size(320, 568);
        tester.view.devicePixelRatio = 1.0;
        addTearDown(tester.view.reset);

        await tester.pumpWidget(
          buildApp(
            const CreateNewPasswordScreen(),
            theme: AppTheme.darkTheme,
            locale: const Locale('fr'),
          ),
        );
        await tester.pumpAndSettle();
        expect(find.text('Créer un nouveau mot de passe'), findsOneWidget);
        expect(find.text('Réinitialiser le mot de passe'), findsOneWidget);
        expect(tester.takeException(), isNull);

        await tester.pumpWidget(
          buildApp(
            const CreateNewPasswordScreen(),
            theme: AppTheme.lightTheme,
            locale: const Locale('ar'),
          ),
        );
        await tester.pumpAndSettle();
        expect(find.text('إنشاء كلمة مرور جديدة'), findsOneWidget);
        expect(find.text('إعادة تعيين كلمة المرور'), findsOneWidget);
        expect(tester.takeException(), isNull);
      },
    );
  });
}
