import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:multai_mobile/core/design/components.dart';
import 'package:multai_mobile/core/network/api_client.dart';
import 'package:multai_mobile/features/photo_approval/data/datasources/photo_approval_remote_datasource.dart';
import 'package:multai_mobile/features/photo_approval/domain/entities/removal_request.dart';
import 'package:multai_mobile/features/photo_approval/presentation/screens/widgets/removal_request_sheet.dart';

class _FakeApi implements ApiClient {
  Map<String, dynamic>? body;

  @override
  Future<dynamic> post(
    String endpoint, {
    Map<String, dynamic>? body,
    bool requiresAuth = false,
  }) async {
    this.body = body;
    return {'photo_status': 'in_review'};
  }

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

void main() {
  group('decide', () {
    test('sends the reason and the note the API expects', () async {
      final api = _FakeApi();
      final source = PhotoApprovalRemoteDataSourceImpl(apiClient: api);

      await source.decide(
        photoId: 'p',
        decision: 'rejected',
        removal: const RemovalRequest(reason: RemovalReason.notMe),
      );
      expect(api.body, {'decision': 'rejected', 'reason': 'not_me'});

      await source.decide(
        photoId: 'p',
        decision: 'rejected',
        removal: const RemovalRequest(
          reason: RemovalReason.other,
          note: 'My badge',
        ),
      );
      expect(api.body, {
        'decision': 'rejected',
        'reason': 'other',
        'note': 'My badge',
      });

      await source.decide(photoId: 'p', decision: 'approved');
      expect(api.body, {'decision': 'approved'});
    });
  });

  group('RemovalRequestSheet', () {
    late Future<RemovalRequest?> result;

    Future<void> open(WidgetTester tester) async {
      tester.view.physicalSize = const Size(375, 667);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      await tester.pumpWidget(
        MaterialApp(
          home: Builder(
            builder: (context) => TextButton(
              onPressed: () => result = showRemovalRequestSheet(context),
              child: const Text('open'),
            ),
          ),
        ),
      );
      await tester.tap(find.text('open'));
      await tester.pumpAndSettle();
    }

    bool canSend(WidgetTester tester) =>
        tester.widget<MButton>(find.widgetWithText(MButton, 'Send request')).onPressed != null;

    testWidgets('needs a reason', (tester) async {
      await open(tester);
      expect(canSend(tester), isFalse);

      await tester.tap(find.text('Privacy'));
      await tester.pumpAndSettle();
      expect(canSend(tester), isTrue);

      await tester.ensureVisible(find.text('Send request'));
      await tester.tap(find.text('Send request'));
      await tester.pumpAndSettle();
      final removal = await result;
      expect(removal?.reason, RemovalReason.privacy);
      expect(removal?.note, isNull);
    });

    testWidgets('needs a text for Other', (tester) async {
      await open(tester);
      await tester.tap(find.text('Other'));
      await tester.pumpAndSettle();
      expect(canSend(tester), isFalse);

      await tester.enterText(find.byType(TextField), '   ');
      await tester.pumpAndSettle();
      expect(canSend(tester), isFalse);

      await tester.enterText(find.byType(TextField), ' My badge ');
      await tester.pumpAndSettle();
      await tester.ensureVisible(find.text('Send request'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Send request'));
      await tester.pumpAndSettle();
      expect((await result)?.note, 'My badge');
    });

    testWidgets('not me only takes the member off the photo', (tester) async {
      await open(tester);
      await tester.tap(find.text("It's not me"));
      await tester.pumpAndSettle();

      expect(find.textContaining('The others in it keep it.'), findsOneWidget);
      await tester.ensureVisible(find.text('Remove from my photos'));
      await tester.tap(find.text('Remove from my photos'));
      await tester.pumpAndSettle();
      expect((await result)?.reason, RemovalReason.notMe);
    });

    testWidgets('cancelling sends nothing', (tester) async {
      await open(tester);
      await tester.ensureVisible(find.text('Cancel'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Cancel'));
      await tester.pumpAndSettle();
      expect(await result, isNull);
    });
  });
}
