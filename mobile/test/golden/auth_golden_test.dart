import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:multai_mobile/features/auth/presentation/screens/login/login_page.dart';

import 'golden_helper.dart';

void main() {
  setUpAll(loadFigmaFonts);

  testWidgets('login (Figma 36:6329)', (tester) async {
    await pumpFigmaFrame(
      tester,
      LoginView(
        email: TextEditingController(),
        password: TextEditingController(),
        onSubmit: () {},
        onSignUp: () {},
        onForgotPassword: () {},
      ),
    );
    await expectLater(find.byType(LoginView), matchesGoldenFile('goldens/login.png'));
  });
}
