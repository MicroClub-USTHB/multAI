import 'dart:async';

import 'package:bloc_test/bloc_test.dart';
import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:mocktail/mocktail.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:multai_mobile/core/theme/theme.dart';
import 'package:multai_mobile/features/auth/presentation/blocs/auth_bloc.dart';
import 'package:multai_mobile/features/auth/presentation/screens/otp/widgets/otp_code_input.dart';
import 'package:multai_mobile/features/auth/presentation/screens/otp/widgets/otp_resend_modals.dart';
import 'package:multai_mobile/features/auth/presentation/screens/register/register_page.dart';
import 'package:multai_mobile/l10n/app_localizations.dart';

class MockAuthBloc extends MockBloc<AuthEvent, AuthState> implements AuthBloc {}

void main() {
  late MockAuthBloc mockAuthBloc;

  setUpAll(() {
    GoogleFonts.config.allowRuntimeFetching = false;
    registerFallbackValue(ResetAuth());
    registerFallbackValue(ResendOtpRequested(pendingToken: 'token'));
    registerFallbackValue(
      VerifyOtpRequested(
        email: 'john.doe@gmail.com',
        password: 'Password1!',
        otp: '123456',
      ),
    );
  });

  setUp(() async {
    TestWidgetsFlutterBinding.ensureInitialized();
    SharedPreferences.setMockInitialValues({});
    FlutterSecureStorage.setMockInitialValues({});

    mockAuthBloc = MockAuthBloc();
  });

  Widget buildOtpApp({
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
      home: BlocProvider<AuthBloc>.value(
        value: mockAuthBloc,
        child: const RegisterPage(),
      ),
    );
  }

  group('maskEmail', () {
    test('masks standard and short emails consistently', () {
      expect(maskEmail('john.doe@gmail.com'), equals('jo***@gmail.com'));
      expect(maskEmail('ab@example.com'), equals('a***@example.com'));
      expect(maskEmail('a@b.co'), equals('a***@b.co'));
      expect(maskEmail('not-an-email'), equals('not-an-email'));
    });
  });

  group('OTP Verification Screen & Resend Modals', () {
    testWidgets(
      'Not Filled, Active, and Filled states toggle Verify button and submit VerifyOtpRequested',
      (tester) async {
        final initial = AuthOtpSent(
          email: 'john.doe@gmail.com',
          pendingToken: 'pending-1',
        );
        when(() => mockAuthBloc.state).thenReturn(initial);

        await tester.pumpWidget(buildOtpApp());
        await tester.pumpAndSettle();

        // Not Filled state: Verify disabled, Change email enabled
        expect(find.text('Verify your email'), findsOneWidget);
        expect(
          find.text('Please enter the 6 digit code we sent to your email'),
          findsOneWidget,
        );
        expect(find.text("Didn't receive anything?"), findsOneWidget);
        expect(find.text('Resend code'), findsOneWidget);
        expect(find.text('Change email'), findsOneWidget);

        final verifyButtonBefore = tester.widget<ElevatedButton>(
          find.widgetWithText(ElevatedButton, 'Verify'),
        );
        expect(verifyButtonBefore.onPressed, isNull);

        // Partial input (Active state): Verify still disabled
        await tester.enterText(find.byType(TextFormField).first, '12');
        await tester.pumpAndSettle();
        expect(find.text('1'), findsOneWidget);
        expect(find.text('2'), findsOneWidget);
        final verifyButtonPartial = tester.widget<ElevatedButton>(
          find.widgetWithText(ElevatedButton, 'Verify'),
        );
        expect(verifyButtonPartial.onPressed, isNull);

        // Filled state (6 digits): Verify enabled and dispatches VerifyOtpRequested
        await tester.enterText(find.byType(TextFormField).first, '123456');
        await tester.pumpAndSettle();
        final verifyButtonFilled = tester.widget<ElevatedButton>(
          find.widgetWithText(ElevatedButton, 'Verify'),
        );
        expect(verifyButtonFilled.onPressed, isNotNull);

        await tester.tap(find.text('Verify'));
        await tester.pump();

        verify(
          () => mockAuthBloc.add(
            any(
              that: isA<VerifyOtpRequested>()
                  .having((e) => e.email, 'email', 'john.doe@gmail.com')
                  .having((e) => e.otp, 'otp', '123456'),
            ),
          ),
        ).called(1);
      },
    );

    testWidgets(
      'Error state keeps user on OTP screen, shows Incorrect code message & Try again CTA',
      (tester) async {
        final controller = StreamController<AuthState>.broadcast();
        addTearDown(controller.close);

        final initial = AuthOtpSent(
          email: 'john.doe@gmail.com',
          pendingToken: 'pending-1',
        );
        whenListen(mockAuthBloc, controller.stream, initialState: initial);

        await tester.pumpWidget(buildOtpApp());
        await tester.pumpAndSettle();

        await tester.enterText(find.byType(TextFormField).first, '000000');
        await tester.pumpAndSettle();
        await tester.tap(find.text('Verify'));
        await tester.pump();

        controller.add(AuthLoading());
        await tester.pump();
        expect(find.text('Verify your email'), findsOneWidget);

        controller.add(AuthFailure(message: 'Invalid OTP'));
        await tester.pumpAndSettle();

        // Still on OTP screen with red error state & Try again CTA
        expect(find.text('Verify your email'), findsOneWidget);
        expect(find.text('Incorrect code. Please try again.'), findsOneWidget);
        expect(find.text('Try again'), findsOneWidget);
        final otpInput = tester.widget<OtpCodeInput>(find.byType(OtpCodeInput));
        expect(otpInput.hasError, isTrue);

        // Tapping Try again clears OTP & error and returns to disabled Verify
        await tester.tap(find.text('Try again'));
        await tester.pumpAndSettle();

        expect(find.text('Incorrect code. Please try again.'), findsNothing);
        expect(find.text('Verify'), findsOneWidget);
        final otpAfterClear = tester.widget<OtpCodeInput>(
          find.byType(OtpCodeInput),
        );
        expect(otpAfterClear.hasError, isFalse);
        expect(otpAfterClear.controller.text, isEmpty);
      },
    );

    testWidgets(
      'Resend confirmation modal masks email and shows Code sent modal on ResendOtpSuccess',
      (tester) async {
        final controller = StreamController<AuthState>.broadcast();
        addTearDown(controller.close);

        final initial = AuthOtpSent(
          email: 'john.doe@gmail.com',
          pendingToken: 'pending-1',
        );
        whenListen(mockAuthBloc, controller.stream, initialState: initial);

        await tester.pumpWidget(buildOtpApp());
        await tester.pumpAndSettle();

        // Tap Resend code -> opens confirmation modal
        await tester.tap(find.text('Resend code'));
        await tester.pumpAndSettle();

        expect(find.text('Resend code?'), findsOneWidget);
        expect(find.textContaining('jo***@gmail.com', findRichText: true), findsOneWidget);
        expect(find.text('Cancel'), findsOneWidget);
        expect(find.text('Resend'), findsOneWidget);

        // Confirm resend -> dispatches ResendOtpRequested
        await tester.tap(find.text('Resend'));
        await tester.pumpAndSettle();

        verify(
          () => mockAuthBloc.add(
            any(
              that: isA<ResendOtpRequested>().having(
                (e) => e.pendingToken,
                'pendingToken',
                'pending-1',
              ),
            ),
          ),
        ).called(1);

        // Emit ResendOtpSuccess -> opens Code sent modal
        controller.add(ResendOtpSuccess(pendingToken: 'pending-2'));
        await tester.pumpAndSettle();

        expect(find.text('Code sent'), findsOneWidget);
        expect(
          find.text(
            'A new verification code has been sent to your email address.',
          ),
          findsOneWidget,
        );
        expect(find.text('Continue'), findsOneWidget);

        await tester.tap(find.text('Continue'));
        await tester.pumpAndSettle();
        expect(find.text('Code sent'), findsNothing);
      },
    );

    testWidgets(
      'Resend failure opens Couldnt send code modal and retries on Try again',
      (tester) async {
        final controller = StreamController<AuthState>.broadcast();
        addTearDown(controller.close);

        final initial = AuthOtpSent(
          email: 'john.doe@gmail.com',
          pendingToken: 'pending-1',
        );
        whenListen(mockAuthBloc, controller.stream, initialState: initial);

        await tester.pumpWidget(buildOtpApp());
        await tester.pumpAndSettle();

        await tester.tap(find.text('Resend code'));
        await tester.pumpAndSettle();
        await tester.tap(find.text('Resend'));
        await tester.pumpAndSettle();

        controller.add(AuthFailure(message: 'Rate limit exceeded'));
        await tester.pumpAndSettle();

        expect(find.text("Couldn't send code"), findsOneWidget);
        expect(find.text('Cancel'), findsOneWidget);
        expect(find.text('Try again'), findsOneWidget);

        await tester.tap(find.text('Try again'));
        await tester.pumpAndSettle();

        verify(() => mockAuthBloc.add(any<ResendOtpRequested>())).called(2);
      },
    );

    testWidgets(
      'Change email dispatches ResetAuth and returns to Sign Up screen',
      (tester) async {
        final initial = AuthOtpSent(
          email: 'john.doe@gmail.com',
          pendingToken: 'pending-1',
        );
        when(() => mockAuthBloc.state).thenReturn(initial);

        await tester.pumpWidget(buildOtpApp());
        await tester.pumpAndSettle();

        await tester.tap(find.text('Change email'));
        await tester.pumpAndSettle();

        verify(() => mockAuthBloc.add(any<ResetAuth>())).called(1);
        expect(find.text('Join the album'), findsOneWidget);
      },
    );

    testWidgets(
      'renders cleanly in Dark Mode and narrow 320dp French & Arabic RTL viewports',
      (tester) async {
        tester.view.physicalSize = const Size(320, 568);
        tester.view.devicePixelRatio = 1.0;
        addTearDown(tester.view.reset);

        final initial = AuthOtpSent(
          email: 'john.doe@gmail.com',
          pendingToken: 'pending-1',
        );
        when(() => mockAuthBloc.state).thenReturn(initial);

        await tester.pumpWidget(
          buildOtpApp(theme: AppTheme.darkTheme, locale: const Locale('fr')),
        );
        await tester.pumpAndSettle();
        expect(find.text('Vérifiez votre e-mail'), findsOneWidget);
        expect(find.text("Changer d'e-mail"), findsOneWidget);
        expect(tester.takeException(), isNull);

        // Open Resend modal in narrow French Dark Mode
        await tester.tap(find.text('Renvoyer le code'));
        await tester.pumpAndSettle();
        expect(find.text('Renvoyer le code ?'), findsOneWidget);
        expect(tester.takeException(), isNull);
        await tester.tap(find.text('Annuler'));
        await tester.pumpAndSettle();

        // Arabic RTL Light Mode
        await tester.pumpWidget(
          buildOtpApp(theme: AppTheme.lightTheme, locale: const Locale('ar')),
        );
        await tester.pumpAndSettle();
        expect(find.text('تحقق من بريدك الإلكتروني'), findsOneWidget);
        expect(find.text('تغيير البريد الإلكتروني'), findsOneWidget);
        expect(tester.takeException(), isNull);
      },
    );
  });
}
