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
import 'package:multai_mobile/core/widgets/multiai_mascot.dart';
import 'package:multai_mobile/features/auth/presentation/blocs/auth_bloc.dart';
import 'package:multai_mobile/features/auth/presentation/screens/register/register_page.dart';
import 'package:multai_mobile/features/auth/presentation/widgets/auth_field_error.dart';
import 'package:multai_mobile/l10n/app_localizations.dart';

class MockAuthBloc extends MockBloc<AuthEvent, AuthState> implements AuthBloc {}

void main() {
  late MockAuthBloc mockAuthBloc;

  setUpAll(() {
    GoogleFonts.config.allowRuntimeFetching = false;
    registerFallbackValue(
      SendOtpRequested(email: 'test@test.com', password: 'Password1!'),
    );
    registerFallbackValue(
      VerifyOtpRequested(
        email: 'test@test.com',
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
    when(() => mockAuthBloc.state).thenReturn(AuthInitial());
  });

  Widget buildTestWidget({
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

  testWidgets('renders redesigned Figma signup layout and neutral mascot', (
    WidgetTester tester,
  ) async {
    await tester.pumpWidget(buildTestWidget());
    await tester.pumpAndSettle();

    expect(find.text('Join the album'), findsOneWidget);
    expect(find.text('Your memories are just a click away'), findsOneWidget);
    expect(find.text('Full Name'), findsOneWidget);
    expect(find.text('Email'), findsOneWidget);
    expect(find.text('Password'), findsOneWidget);
    expect(find.text('Confirm password'), findsOneWidget);
    expect(find.text('Sign up'), findsOneWidget);
    expect(find.text('Log in'), findsOneWidget);

    final mascot = tester.widget<MultiAiMascot>(find.byType(MultiAiMascot));
    expect(mascot.pose, equals(MascotPose.neutral));
  });

  testWidgets('mascot reacts to field focus and password visibility toggles', (
    WidgetTester tester,
  ) async {
    await tester.pumpWidget(buildTestWidget());
    await tester.pumpAndSettle();

    // Focus Full Name -> lookDown
    await tester.tap(find.byType(TextFormField).at(0));
    await tester.pumpAndSettle();
    expect(
      tester.widget<MultiAiMascot>(find.byType(MultiAiMascot)).pose,
      equals(MascotPose.lookDown),
    );

    // Focus Email -> lookDown
    await tester.tap(find.byType(TextFormField).at(1));
    await tester.pumpAndSettle();
    expect(
      tester.widget<MultiAiMascot>(find.byType(MultiAiMascot)).pose,
      equals(MascotPose.lookDown),
    );

    // Focus obscured Password -> lookUp
    await tester.ensureVisible(find.byType(TextFormField).at(2));
    await tester.tap(find.byType(TextFormField).at(2));
    await tester.pumpAndSettle();
    expect(
      tester.widget<MultiAiMascot>(find.byType(MultiAiMascot)).pose,
      equals(MascotPose.lookUp),
    );

    // Reveal Password -> lookDown
    await tester.tap(find.byType(IconButton).at(0));
    await tester.pumpAndSettle();
    expect(
      tester.widget<MultiAiMascot>(find.byType(MultiAiMascot)).pose,
      equals(MascotPose.lookDown),
    );

    // Focus obscured Confirm Password -> lookUp
    await tester.ensureVisible(find.byType(TextFormField).at(3));
    await tester.tap(find.byType(TextFormField).at(3));
    await tester.pumpAndSettle();
    expect(
      tester.widget<MultiAiMascot>(find.byType(MultiAiMascot)).pose,
      equals(MascotPose.lookUp),
    );

    // Reveal Confirm Password -> lookDown
    await tester.tap(find.byType(IconButton).at(1));
    await tester.pumpAndSettle();
    expect(
      tester.widget<MultiAiMascot>(find.byType(MultiAiMascot)).pose,
      equals(MascotPose.lookDown),
    );
  });

  testWidgets(
    'shows inline AuthFieldError & sad mascot on invalid submit, then sends SendOtpRequested when valid',
    (WidgetTester tester) async {
      await tester.pumpWidget(buildTestWidget());
      await tester.pumpAndSettle();

      // Empty submit triggers inline errors and sad mascot
      await tester.ensureVisible(find.text('Sign up'));
      await tester.tap(find.text('Sign up'));
      await tester.pumpAndSettle();

      expect(find.byType(AuthFieldError), findsNWidgets(4));
      expect(
        tester.widget<MultiAiMascot>(find.byType(MultiAiMascot)).pose,
        equals(MascotPose.sad),
      );
      verifyNever(() => mockAuthBloc.add(any()));

      // Fill all fields with valid data
      await tester.enterText(find.byType(TextFormField).at(0), 'Alaa');
      await tester.enterText(find.byType(TextFormField).at(1), 'test@test.com');
      await tester.enterText(find.byType(TextFormField).at(2), 'Password1!');
      await tester.enterText(find.byType(TextFormField).at(3), 'Password1!');

      await tester.ensureVisible(find.text('Sign up'));
      await tester.tap(find.text('Sign up'));
      await tester.pumpAndSettle();

      verify(
        () => mockAuthBloc.add(
          any(
            that: isA<SendOtpRequested>()
                .having((e) => e.email, 'email', 'test@test.com')
                .having((e) => e.password, 'password', 'Password1!'),
          ),
        ),
      ).called(1);
    },
  );

  testWidgets('shows OTP input when AuthOtpSent state is emitted', (
    WidgetTester tester,
  ) async {
    whenListen(
      mockAuthBloc,
      Stream.fromIterable([
        AuthOtpSent(email: 'test@test.com', pendingToken: 'token'),
      ]),
      initialState: AuthOtpSent(email: 'test@test.com', pendingToken: 'token'),
    );

    await tester.pumpWidget(buildTestWidget());
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 100));

    expect(find.text('Verify your email'), findsOneWidget);
    expect(find.text('Verify'), findsOneWidget);
    expect(find.text('Resend code'), findsOneWidget);
    expect(find.text('Change email'), findsOneWidget);
  });

  testWidgets('sends VerifyOtpRequested when Verify is tapped', (
    WidgetTester tester,
  ) async {
    whenListen(
      mockAuthBloc,
      Stream.fromIterable([
        AuthOtpSent(email: 'test@test.com', pendingToken: 'token'),
      ]),
      initialState: AuthOtpSent(email: 'test@test.com', pendingToken: 'token'),
    );

    await tester.pumpWidget(buildTestWidget());
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 100));

    await tester.enterText(find.byType(TextFormField).first, '123456');
    await tester.pump();

    await tester.ensureVisible(find.text('Verify'));
    await tester.tap(find.text('Verify'));
    await tester.pump();

    verify(() => mockAuthBloc.add(any<VerifyOtpRequested>())).called(1);
  });

  testWidgets('shows loading indicator and disables CTA when AuthLoading', (
    WidgetTester tester,
  ) async {
    when(() => mockAuthBloc.state).thenReturn(AuthLoading());

    await tester.pumpWidget(buildTestWidget());
    await tester.pump();

    expect(find.byType(CircularProgressIndicator), findsOneWidget);
    final button = tester.widget<ElevatedButton>(find.byType(ElevatedButton));
    expect(button.onPressed, isNull);
  });

  testWidgets('shows error snackbar and sad mascot on AuthFailure', (
    WidgetTester tester,
  ) async {
    whenListen(
      mockAuthBloc,
      Stream<AuthState>.fromIterable([
        AuthFailure(message: 'Email already registered'),
      ]),
      initialState: AuthInitial(),
    );

    await tester.pumpWidget(buildTestWidget());
    await tester.pumpAndSettle();

    expect(find.text('Email already registered'), findsOneWidget);
    expect(
      tester.widget<MultiAiMascot>(find.byType(MultiAiMascot)).pose,
      equals(MascotPose.sad),
    );
  });

  testWidgets(
    'renders cleanly in Dark Mode and narrow 320dp French & Arabic viewports',
    (WidgetTester tester) async {
      tester.view.physicalSize = const Size(320, 568);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(tester.view.reset);

      await tester.pumpWidget(
        buildTestWidget(theme: AppTheme.darkTheme, locale: const Locale('fr')),
      );
      await tester.pumpAndSettle();
      expect(find.text("Rejoindre l'album"), findsOneWidget);
      expect(find.text("S'inscrire"), findsOneWidget);
      expect(tester.takeException(), isNull);

      await tester.pumpWidget(
        buildTestWidget(theme: AppTheme.lightTheme, locale: const Locale('ar')),
      );
      await tester.pumpAndSettle();
      expect(find.text('انضم إلى الألبوم'), findsOneWidget);
      expect(find.text('إنشاء حساب'), findsOneWidget);
      expect(tester.takeException(), isNull);
    },
  );
}
