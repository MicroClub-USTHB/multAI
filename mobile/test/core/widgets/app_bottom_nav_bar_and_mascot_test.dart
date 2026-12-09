import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:multai_mobile/core/constants/nav_items.dart';
import 'package:multai_mobile/core/theme/theme.dart';
import 'package:multai_mobile/core/widgets/app_bottom_nav_bar.dart';
import 'package:multai_mobile/core/widgets/multiai_mascot.dart';
import 'package:multai_mobile/l10n/app_localizations.dart';

Widget _wrapWithApp(
  Widget child, {
  ThemeData? theme,
  Locale locale = const Locale('en'),
  Size surfaceSize = const Size(390, 844),
}) {
  return MediaQuery(
    data: MediaQueryData(size: surfaceSize),
    child: MaterialApp(
      theme: theme ?? AppTheme.lightTheme,
      locale: locale,
      supportedLocales: AppLocalizations.supportedLocales,
      localizationsDelegates: const [
        AppLocalizations.delegate,
        GlobalMaterialLocalizations.delegate,
        GlobalWidgetsLocalizations.delegate,
        GlobalCupertinoLocalizations.delegate,
      ],
      home: Scaffold(
        extendBody: true,
        body: const SizedBox.expand(),
        bottomNavigationBar: child,
      ),
    ),
  );
}

void main() {
  setUpAll(() {
    GoogleFonts.config.allowRuntimeFetching = false;
  });

  group('NavItemData ordering & assets', () {
    test('matches Figma order: Home, Events, Gallery, Profile', () {
      expect(
        navItems.map((e) => e.item).toList(),
        equals([
          NavItem.home,
          NavItem.event,
          NavItem.gallery,
          NavItem.account,
        ]),
      );
      expect(navItems.first.iconAsset, equals(AppIcons.navHome));
      expect(navItems.first.activeIconAsset, equals(AppIcons.navHomeFilled));
    });
  });

  group('AppBottomNavBar', () {
    testWidgets('shows only active tab label and triggers onTap on tap', (
      tester,
    ) async {
      var selectedIndex = 0;

      await tester.pumpWidget(
        StatefulBuilder(
          builder: (context, setState) {
            return _wrapWithApp(
              AppBottomNavBar(
                currentIndex: selectedIndex,
                onTap: (idx) => setState(() => selectedIndex = idx),
              ),
            );
          },
        ),
      );
      await tester.pumpAndSettle();

      // Initially Home is active and only its label is shown.
      expect(find.text('Home'), findsOneWidget);
      expect(find.text('Events'), findsNothing);
      expect(find.text('Gallery'), findsNothing);
      expect(find.text('Profile'), findsNothing);

      // Tap Events tab via semantic label.
      await tester.tap(find.byTooltip('Events'));
      await tester.pumpAndSettle();

      expect(selectedIndex, equals(1));
      expect(find.text('Events'), findsOneWidget);
      expect(find.text('Home'), findsNothing);

      // Tap Gallery tab.
      await tester.tap(find.byTooltip('Gallery'));
      await tester.pumpAndSettle();

      expect(selectedIndex, equals(2));
      expect(find.text('Gallery'), findsOneWidget);

      // Tap Profile tab.
      await tester.tap(find.byTooltip('Profile'));
      await tester.pumpAndSettle();

      expect(selectedIndex, equals(3));
      expect(find.text('Profile'), findsOneWidget);
    });

    testWidgets('renders cleanly in Dark Mode without overflow', (
      tester,
    ) async {
      await tester.pumpWidget(
        _wrapWithApp(
          AppBottomNavBar(currentIndex: 1, onTap: (_) {}),
          theme: AppTheme.darkTheme,
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Events'), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets(
      'renders cleanly on narrow 320dp viewport in French and Arabic RTL',
      (tester) async {
        tester.view.physicalSize = const Size(320, 640);
        tester.view.devicePixelRatio = 1.0;
        addTearDown(tester.view.reset);

        await tester.pumpWidget(
          _wrapWithApp(
            AppBottomNavBar(currentIndex: 1, onTap: (_) {}),
            locale: const Locale('fr'),
            surfaceSize: const Size(320, 640),
          ),
        );
        await tester.pumpAndSettle();
        expect(find.text('Événements'), findsOneWidget);
        expect(tester.takeException(), isNull);

        await tester.pumpWidget(
          _wrapWithApp(
            AppBottomNavBar(currentIndex: 0, onTap: (_) {}),
            locale: const Locale('ar'),
            surfaceSize: const Size(320, 640),
          ),
        );
        await tester.pumpAndSettle();
        expect(find.text('الرئيسية'), findsOneWidget);
        expect(tester.takeException(), isNull);
      },
    );
  });

  group('MultiAiMascot', () {
    test('all MascotPose values resolve to non-empty mascot PNG paths', () {
      for (final pose in MascotPose.values) {
        expect(pose.assetPath, startsWith('assets/images/mascot/'));
        expect(pose.assetPath, endsWith('.png'));
      }
    });

    testWidgets('switches poses cleanly and supports decorations & float', (
      tester,
    ) async {
      var pose = MascotPose.neutral;

      await tester.pumpWidget(
        MaterialApp(
          theme: AppTheme.lightTheme,
          home: Scaffold(
            body: StatefulBuilder(
              builder: (context, setState) {
                return Column(
                  children: [
                    MultiAiMascot(
                      pose: pose,
                      size: AppThemeMetrics.mascotSizeMd,
                      decoration: MascotDecoration.sparkles,
                    ),
                    const MultiAiMascot(
                      pose: MascotPose.sad,
                      size: AppThemeMetrics.mascotSizeSm,
                      decoration: MascotDecoration.questionMarks,
                      floatAnimation: true,
                    ),
                    TextButton(
                      onPressed: () =>
                          setState(() => pose = MascotPose.lookDown),
                      child: const Text('Look down'),
                    ),
                  ],
                );
              },
            ),
          ),
        ),
      );
      await tester.pump(const Duration(milliseconds: 200));

      expect(find.byType(MultiAiMascot), findsNWidgets(2));
      expect(tester.takeException(), isNull);

      await tester.tap(find.text('Look down'));
      await tester.pump(AppThemeMetrics.durationFast);
      expect(tester.takeException(), isNull);
    });
  });
}
