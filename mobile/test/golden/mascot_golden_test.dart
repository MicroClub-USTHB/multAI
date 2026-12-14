import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:multai_mobile/core/design/mascot.dart';

import 'golden_helper.dart';

void main() {
  setUpAll(loadFigmaFonts);

  testWidgets('mascot moods', (tester) async {
    await pumpFigmaFrame(
      tester,
      const ColoredBox(
        color: Colors.white,
        child: Center(
          child: Wrap(
            spacing: 20,
            children: [
              Mascot(animate: false),
              Mascot(animate: false, mood: MascotMood.down),
              Mascot(animate: false, mood: MascotMood.up),
              Mascot(animate: false, mood: MascotMood.sad),
            ],
          ),
        ),
      ),
      size: const Size(640, 200),
    );
    await expectLater(find.byType(Wrap), matchesGoldenFile('goldens/mascot.png'));
  });
}
