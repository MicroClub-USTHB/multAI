import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:multai_mobile/core/design/theme.dart';
import 'package:multai_mobile/core/widgets/app_bottom_nav_bar.dart';
import 'package:multai_mobile/features/auth/presentation/screens/forgot_password_page.dart';
import 'package:multai_mobile/features/auth/presentation/screens/login/login_page.dart';
import 'package:multai_mobile/features/auth/presentation/screens/register/register_page.dart';
import 'package:multai_mobile/features/auth/presentation/widgets/auth_kit.dart';
import 'package:multai_mobile/l10n/app_localizations.dart';

void main() {
  Widget buildLocalized(
    Widget home, {
    required Locale locale,
    ThemeData? theme,
  }) {
    return MaterialApp(
      theme: theme ?? MTheme.light,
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

  testWidgets('AppBottomNavBar localizes labels and avoids overflow on 320dp FR & AR RTL', (tester) async {
    tester.view.physicalSize = const Size(320, 568);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.reset);

    // French Dark Mode on Events tab ("Événements" is the longest label)
    await tester.pumpWidget(
      buildLocalized(
        Scaffold(
          bottomNavigationBar: AppBottomNavBar(currentIndex: 1, onTap: (_) {}),
        ),
        locale: const Locale('fr'),
        theme: MTheme.dark,
      ),
    );
    await tester.pump(const Duration(milliseconds: 350));
    expect(find.text('Événements'), findsOneWidget);
    expect(tester.takeException(), isNull);

    // Arabic RTL Light Mode on Profile tab
    await tester.pumpWidget(
      buildLocalized(
        Scaffold(
          bottomNavigationBar: AppBottomNavBar(currentIndex: 3, onTap: (_) {}),
        ),
        locale: const Locale('ar'),
        theme: MTheme.light,
      ),
    );
    await tester.pump(const Duration(milliseconds: 350));
    expect(find.text('الملف'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('LoginView, RegisterView, OtpStep, and ForgotPasswordPage localize cleanly in FR & AR RTL', (tester) async {
    tester.view.physicalSize = const Size(320, 568);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.reset);

    // Login — French Dark Mode
    await tester.pumpWidget(
      buildLocalized(
        LoginView(
          email: TextEditingController(),
          password: TextEditingController(),
          onSubmit: () {},
          onSignUp: () {},
          onForgotPassword: () {},
        ),
        locale: const Locale('fr'),
        theme: MTheme.dark,
      ),
    );
    await tester.pump(const Duration(milliseconds: 100));
    expect(find.text('Bon retour'), findsOneWidget);
    expect(find.text('Se connecter'), findsOneWidget);
    expect(tester.takeException(), isNull);

    // Sign Up — Arabic RTL Light Mode
    await tester.pumpWidget(
      buildLocalized(
        RegisterView(
          name: TextEditingController(),
          email: TextEditingController(),
          password: TextEditingController(text: 'Password1!'),
          confirm: TextEditingController(),
          onSubmit: () {},
          onLogin: () {},
        ),
        locale: const Locale('ar'),
        theme: MTheme.light,
      ),
    );
    await tester.pump(const Duration(milliseconds: 100));
    expect(find.text('انضم إلى الألبوم'), findsOneWidget);
    expect(find.text('قوية'), findsOneWidget);
    expect(tester.takeException(), isNull);

    // OTP — French Dark Mode
    await tester.pumpWidget(
      buildLocalized(
        OtpStep(
          email: 'member@example.com',
          onVerify: (_) {},
          onResend: () async {},
          onBack: () {},
        ),
        locale: const Locale('fr'),
        theme: MTheme.dark,
      ),
    );
    await tester.pump(const Duration(milliseconds: 100));
    expect(find.text('Vérifiez votre e-mail'), findsOneWidget);
    expect(find.text("Changer d'e-mail"), findsOneWidget);
    expect(tester.takeException(), isNull);

    // Forgot Password — Arabic RTL Light Mode
    await tester.pumpWidget(
      buildLocalized(
        const ForgotPasswordPage(),
        locale: const Locale('ar'),
        theme: MTheme.light,
      ),
    );
    await tester.pump(const Duration(milliseconds: 100));
    expect(find.text('نسيت كلمة المرور؟'), findsOneWidget);
    expect(find.text('إرسال الرمز'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });
}
