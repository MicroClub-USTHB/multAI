import 'dart:async';

import 'package:bloc_test/bloc_test.dart';
import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mocktail/mocktail.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:multai_mobile/core/design/theme.dart';
import 'package:multai_mobile/features/auth/presentation/blocs/auth_bloc.dart';
import 'package:multai_mobile/features/auth/presentation/screens/register/register_page.dart';
import 'package:multai_mobile/features/auth/presentation/widgets/auth_kit.dart';

class MockAuthBloc extends MockBloc<AuthEvent, AuthState> implements AuthBloc {}

void main() {
  late MockAuthBloc bloc;

  setUpAll(() {
    registerFallbackValue(SendOtpRequested(email: 'test@test.com', password: 'Password1!'));
    registerFallbackValue(VerifyOtpRequested(email: 'test@test.com', password: 'Password1!', otp: '123456'));
  });

  setUp(() async {
    SharedPreferences.setMockInitialValues({});
    FlutterSecureStorage.setMockInitialValues({});
    final view = TestWidgetsFlutterBinding.instance.platformDispatcher.views.first;
    view.physicalSize = const Size(430, 1400);
    view.devicePixelRatio = 1;
    addTearDown(view.reset);
    bloc = MockAuthBloc();
    when(() => bloc.state).thenReturn(AuthInitial());
  });

  Widget app() => MaterialApp(
    theme: MTheme.light,
    home: BlocProvider<AuthBloc>.value(value: bloc, child: const RegisterPage()),
  );

  Future<void> fill(WidgetTester tester, {String name = 'Wail', String email = 'me@example.com', String password = 'Password1!', String? confirm}) async {
    final fields = find.byType(TextField);
    await tester.enterText(fields.at(0), name);
    await tester.enterText(fields.at(1), email);
    await tester.enterText(fields.at(2), password);
    await tester.enterText(fields.at(3), confirm ?? password);
  }

  testWidgets('shows the Figma sign-up form', (tester) async {
    await tester.pumpWidget(app());
    await tester.pump();
    expect(find.text('Join the album'), findsOneWidget);
    for (final label in ['Full Name', 'Email', 'Password', 'Confirm password', 'Sign up']) {
      expect(find.text(label), findsOneWidget);
    }
  });

  testWidgets('checks the fields before asking for a code', (tester) async {
    await tester.pumpWidget(app());
    await fill(tester, name: '', password: 'short', confirm: 'other');
    await tester.tap(find.text('Sign up'));
    await tester.pump();
    expect(find.text('Please enter your name'), findsOneWidget);
    expect(find.text('Use at least 8 characters'), findsOneWidget);
    expect(find.text('Passwords don’t match'), findsOneWidget);
    verifyNever(() => bloc.add(any(that: isA<SendOtpRequested>())));
  });

  testWidgets('shows the password strength', (tester) async {
    await tester.pumpWidget(app());
    await tester.enterText(find.byType(TextField).at(2), 'Password1!');
    await tester.pump();
    expect(find.text('Strong'), findsOneWidget);
  });

  testWidgets('asks for a code with a valid form', (tester) async {
    await tester.pumpWidget(app());
    await fill(tester);
    await tester.tap(find.text('Sign up'));
    await tester.pump();
    final sent = verify(() => bloc.add(captureAny(that: isA<SendOtpRequested>()))).captured.single as SendOtpRequested;
    expect(sent.email, 'me@example.com');
    expect(sent.password, 'Password1!');
  });

  testWidgets('moves to the code step and verifies the 6 digits', (tester) async {
    final states = StreamController<AuthState>.broadcast();
    addTearDown(states.close);
    whenListen(bloc, states.stream, initialState: AuthInitial());
    await tester.pumpWidget(app());
    await fill(tester);
    states.add(AuthOtpSent(email: 'me@example.com', pendingToken: 'tok'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 100));

    expect(find.text('Verify your email'), findsOneWidget);
    expect(find.text('Resend code in 60s'), findsOneWidget);

    await tester.enterText(find.byType(TextField).first, '123456');
    await tester.pump();
    final verified = verify(() => bloc.add(captureAny(that: isA<VerifyOtpRequested>()))).captured.first as VerifyOtpRequested;
    expect(verified.otp, '123456');
    expect(verified.email, 'me@example.com');
  });

  test('password rules match the backend', () {
    expect(validateNewPassword('Password1!'), isNull);
    expect(validateNewPassword('password1!'), 'Add an uppercase letter');
    expect(validateNewPassword('Password!!'), 'Add a number');
    expect(validateNewPassword('Password12'), 'Add a special character');
    expect(maskEmail('john@gmail.com'), 'jo***@gmail.com');
  });
}
