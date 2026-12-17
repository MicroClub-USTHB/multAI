import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:multai_mobile/core/network/api_client.dart';
import 'package:multai_mobile/features/gallery/data/models/photo_model.dart';
import 'package:multai_mobile/features/gallery/domain/entities/photo_entity.dart';
import 'package:multai_mobile/features/gallery/presentation/widgets/member_photos.dart';
import 'package:multai_mobile/features/member/data/member_api.dart';

class _FakeApi implements ApiClient {
  final calls = <String>[];

  @override
  Future<dynamic> send(String method, String endpoint, {Object? body, bool requiresAuth = true}) async {
    calls.add('$method $endpoint');
    return {'message': 'Removed from your photos', 'kind': 'own'};
  }

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

Map<String, dynamic> _json({bool? linked}) => {
  'id': 'p1',
  'event_id': 'e1',
  'visibility': 'private',
  'status': 'approved',
  'taken_at': null,
  'day_number': null,
  'created_at': '2026-12-01T10:00:00+00:00',
  'face_count': 1,
  'linked_to_me': ?linked,
};

PhotoEntity _photo({required bool linked}) => PhotoEntity(
  id: 'p1',
  eventId: 'e1',
  visibility: PhotoVisibility.private,
  status: PhotoStatus.approved,
  createdAt: DateTime(2026, 12, 1),
  faceCount: 1,
  linkedToMe: linked,
);

void main() {
  group('linked_to_me', () {
    test('says which photos the matching gave the member', () {
      expect(PhotoModel.fromJson(_json(linked: true)).linkedToMe, isTrue);
      expect(PhotoModel.fromJson(_json(linked: false)).linkedToMe, isFalse);
    });

    test('is false from an older server', () {
      expect(PhotoModel.fromJson(_json()).linkedToMe, isFalse);
    });

    test('survives the local copy of the photo', () {
      final model = PhotoModel.fromJson(_json(linked: true));
      expect(model.copyWithLocalPath('/tmp/p1.jpg').linkedToMe, isTrue);
    });
  });

  test('reporting calls the not-me route of the photo', () async {
    final api = _FakeApi();
    await MemberApi(api).reportNotMe('p1');
    expect(api.calls, ['POST /user/photos/p1/not-me']);
  });

  group('photo menu', () {
    Future<void> openMenu(WidgetTester tester, PhotoEntity photo, {ValueChanged<String>? onRemoved}) async {
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: Center(child: PhotoMenuButton(photo: photo, onRemoved: onRemoved)),
          ),
        ),
      );
      await tester.tap(find.byType(PhotoMenuButton));
      await tester.pumpAndSettle();
    }

    testWidgets('offers "This isn’t me" on a photo the matching gave', (tester) async {
      await openMenu(tester, _photo(linked: true), onRemoved: (_) {});
      expect(find.text('This isn’t me'), findsOneWidget);
    });

    testWidgets('not on a photo of the event the member was not matched to', (tester) async {
      await openMenu(tester, _photo(linked: false), onRemoved: (_) {});
      expect(find.text('This isn’t me'), findsNothing);
    });

    testWidgets('not where the photo cannot leave the list', (tester) async {
      await openMenu(tester, _photo(linked: true));
      expect(find.text('This isn’t me'), findsNothing);
    });
  });
}
