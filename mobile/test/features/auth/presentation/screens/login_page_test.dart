import 'package:bloc_test/bloc_test.dart';
import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:mocktail/mocktail.dart';
import 'package:multai_mobile/core/theme/theme.dart';
import 'package:multai_mobile/core/widgets/multiai_mascot.dart';
import 'package:multai_mobile/features/auth/presentation/blocs/auth_bloc.dart';
import 'package:multai_mobile/features/auth/presentation/screens/login/login_page.dart';
import 'package:multai_mobile/l10n/app_localizations.dart';

class MockAuthBloc extends MockBloc<AuthEvent, AuthState> implements AuthBloc {}

void main() {
  late MockAuthBloc mockAuthBloc;

  setUpAll(() {
    GoogleFonts.config.allowRuntimeFetching = false;
    registerFallbackValue(
      LoginRequested(email: 'user@example.com', password: 'Password1!'),
    );
  });

  setUp(() {
    mockAuthBloc = MockAuthBloc();
    when(() => mockAuthBloc.state).thenReturn(AuthInitial());
  });

  Widget buildLoginApp({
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
        child: const LoginPage(),
      ),
    );
  }

  testWidgets('renders redesigned Figma elements and default neutral mascot', (
    tester,
  ) async {
    await tester.pumpWidget(buildLoginApp());
    await tester.pumpAndSettle();

    expect(find.text('Welcome Back'), findsOneWidget);
    expect(find.text('Your memories are just a click away'), findsOneWidget);
    expect(find.text('Email'), findsOneWidget);
    expect(find.text('Password'), findsOneWidget);
    expect(find.text('Log in'), findsOneWidget);
    expect(find.text('Sign Up'), findsOneWidget);

    final mascot = tester.widget<MultiAiMascot>(find.byType(MultiAiMascot));
    expect(mascot.pose, equals(MascotPose.neutral));
  });

  testWidgets('mascot reacts to email focus, password focus, and eye toggle', (
    tester,
  ) async {
    await tester.pumpWidget(buildLoginApp());
    await tester.pumpAndSettle();

    // Focus email -> lookDown
    await tester.tap(find.byType(TextFormField).at(0));
    await tester.pumpAndSettle();
    expect(
      tester.widget<MultiAiMascot>(find.byType(MultiAiMascot)).pose,
      equals(MascotPose.lookDown),
    );

    // Focus obscured password -> lookUp
    await tester.tap(find.byType(TextFormField).at(1));
    await tester.pumpAndSettle();
    expect(
      tester.widget<MultiAiMascot>(find.byType(MultiAiMascot)).pose,
      equals(MascotPose.lookUp),
    );

    // Reveal password -> lookDown
    await tester.tap(find.byType(IconButton));
    await tester.pumpAndSettle();
    expect(
      tester.widget<MultiAiMascot>(find.byType(MultiAiMascot)).pose,
      equals(MascotPose.lookDown),
    );
  });

  testWidgets('validates inputs and dispatches LoginRequested on valid submit', (
    tester,
  ) async {
    await tester.pumpWidget(buildLoginApp());
    await tester.pumpAndSettle();

    // Empty submit fails validation -> mascot becomes sad & no event added
    await tester.tap(find.text('Log in'));
    await tester.pumpAndSettle();
    expect(
      tester.widget<MultiAiMascot>(find.byType(MultiAiMascot)).pose,
      equals(MascotPose.sad),
    );
    verifyNever(() => mockAuthBloc.add(any()));

    // Enter valid credentials
    await tester.enterText(
      find.byType(TextFormField).at(0),
      'user@example.com',
    );
    await tester.enterText(find.byType(TextFormField).at(1), 'Password1!');
    await tester.ensureVisible(find.text('Log in'));
    await tester.tap(find.text('Log in'));
    await tester.pumpAndSettle();

    verify(
      () => mockAuthBloc.add(
        any(
          that: isA<LoginRequested>()
              .having((e) => e.email, 'email', 'user@example.com')
              .having((e) => e.password, 'password', 'Password1!'),
        ),
      ),
    ).called(1);
  });

  testWidgets('shows loading indicator when AuthLoading is emitted', (
    tester,
  ) async {
    when(() => mockAuthBloc.state).thenReturn(AuthLoading());

    await tester.pumpWidget(buildLoginApp());
    await tester.pump();

    expect(find.byType(CircularProgressIndicator), findsOneWidget);
    final button = tester.widget<ElevatedButton>(find.byType(ElevatedButton));
    expect(button.onPressed, isNull);
  });

  testWidgets('shows error snackbar and sad mascot on AuthFailure', (
    tester,
  ) async {
    whenListen(
      mockAuthBloc,
      Stream<AuthState>.fromIterable([
        AuthFailure(message: 'Invalid credentials'),
      ]),
      initialState: AuthInitial(),
    );

    await tester.pumpWidget(buildLoginApp());
    await tester.pumpAndSettle();

    expect(find.text('Invalid credentials'), findsOneWidget);
    expect(
      tester.widget<MultiAiMascot>(find.byType(MultiAiMascot)).pose,
      equals(MascotPose.sad),
    );
  });

  testWidgets(
    'renders cleanly in Dark Mode and narrow 320dp French & Arabic viewports',
    (tester) async {
      tester.view.physicalSize = const Size(320, 568);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(tester.view.reset);

      await tester.pumpWidget(
        buildLoginApp(theme: AppTheme.darkTheme, locale: const Locale('fr')),
      );
      await tester.pumpAndSettle();
      expect(find.text('Bon retour'), findsOneWidget);
      expect(find.text('Se connecter'), findsOneWidget);
      expect(tester.takeException(), isNull);

      await tester.pumpWidget(
        buildLoginApp(theme: AppTheme.lightTheme, locale: const Locale('ar')),
      );
      await tester.pumpAndSettle();
      expect(find.text('مرحبًا بعودتك'), findsOneWidget);
      expect(find.text('تسجيل الدخول'), findsOneWidget);
      expect(tester.takeException(), isNull);
    },
  );
}
