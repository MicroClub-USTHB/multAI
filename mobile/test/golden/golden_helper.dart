import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:multai_mobile/core/design/theme.dart';

/// Golden comparator with cross-platform (macOS vs Linux CI) font anti-aliasing
/// and JPEG decoder tolerance while still catching real layout or colour regressions.
class TolerantGoldenFileComparator extends LocalFileComparator {
  TolerantGoldenFileComparator(super.testFile, {this.threshold = 0.06});

  final double threshold;

  @override
  Future<bool> compare(Uint8List imageBytes, Uri golden) async {
    final result = await GoldenFileComparator.compareLists(
      imageBytes,
      await getGoldenBytes(golden),
    );
    if (!result.passed && result.diffPercent <= threshold) {
      return true;
    }
    if (!result.passed) {
      final error = await generateFailureOutput(result, golden, basedir);
      throw FlutterError(error);
    }
    return result.passed;
  }
}

/// Renders a screen like the Figma frames (430 × 932, 1×) with the real fonts,
/// so the PNG can be put next to the Figma export.
Future<void> loadFigmaFonts() async {
  final dm = FontLoader('DMSans');
  for (final w in ['Regular', 'Medium', 'SemiBold', 'Bold']) {
    dm.addFont(rootBundle.load('assets/google_fonts/DMSans-$w.ttf'));
  }
  await dm.load();
  final jakarta = FontLoader('PlusJakartaSans')..addFont(rootBundle.load('assets/google_fonts/PlusJakartaSans.ttf'));
  await jakarta.load();
  final lucide = FontLoader('packages/lucide_icons_flutter/Lucide')
    ..addFont(rootBundle.load('packages/lucide_icons_flutter/assets/lucide.ttf'));
  await lucide.load();
  // Material icons for Icons.* glyphs.
  final icons = FontLoader('MaterialIcons');
  try {
    icons.addFont(rootBundle.load('fonts/MaterialIcons-Regular.otf'));
    await icons.load();
  } catch (_) {}
}

Future<void> pumpFigmaFrame(
  WidgetTester tester,
  Widget child, {
  Size size = const Size(430, 932),
  ThemeData? theme,
}) async {
  tester.view.physicalSize = size;
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(
    MaterialApp(
      debugShowCheckedModeBanner: false,
      theme: theme ?? MTheme.light,
      home: child,
    ),
  );
  // Let SVG assets decode, then settle a few frames (animations repeat forever).
  // Entrance animations run up to ~1 s; images decode on real IO.
  for (var i = 0; i < 12; i++) {
    await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 40)));
    await tester.pump(const Duration(milliseconds: 120));
  }
}
