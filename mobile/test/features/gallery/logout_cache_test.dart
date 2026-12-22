import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mocktail/mocktail.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:multai_mobile/core/constants/storage_keys.dart';
import 'package:multai_mobile/core/design/photo_thumb.dart';
import 'package:multai_mobile/core/errors/failure.dart';
import 'package:multai_mobile/core/network/api_client.dart';
import 'package:multai_mobile/core/usecase/usecase.dart';
import 'package:multai_mobile/di/injection_container.dart';
import 'package:multai_mobile/features/account/presentation/bloc/account_bloc.dart';
import 'package:multai_mobile/features/auth/domain/repositories/auth_repository.dart';
import 'package:multai_mobile/features/auth/domain/usecases/logout_usecase.dart';
import 'package:multai_mobile/features/gallery/data/cache/photo_cache_service.dart';
import 'package:multai_mobile/features/gallery/domain/repositories/photo_repository.dart';
import 'package:multai_mobile/features/gallery/presentation/screens/gallery_screen.dart';
import 'package:multai_mobile/features/notifications/services/push_notification_service.dart';

class _Api extends Mock implements ApiClient {}

class _Push extends Mock implements PushNotificationService {}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  late _Api api;
  late Directory root;
  late SharedPreferences prefs;

  setUp(() async {
    SharedPreferences.setMockInitialValues({
      'language': 'fr',
      'seenOnboarding': true,
      'cached_notifications': 'keep',
    });
    FlutterSecureStorage.setMockInitialValues({});
    root = await Directory.systemTemp.createTemp('gallery_logout_test_');
    prefs = await SharedPreferences.getInstance();
    await init();
    await sl.unregister<PhotoCacheService>();
    sl.registerSingleton(
      PhotoCacheService(overrideDir: Directory('${root.path}/gallery_cache')),
    );
    final push = _Push();
    when(push.revokeToken).thenAnswer((_) async {});
    await sl.unregister<PushNotificationService>();
    sl.registerSingleton<PushNotificationService>(push);
    api = _Api();
    await sl.unregister<ApiClient>();
    sl.registerSingleton<ApiClient>(api);
  });

  tearDown(() async {
    await sl.reset();
    await root.delete(recursive: true);
  });

  Future<void> login(String id) async {
    when(
      () => api.post('/user/auth/login', body: any(named: 'body')),
    ).thenAnswer(
      (_) async => {
        'user_id': id,
        'access_token': 'access-$id',
        'refresh_token': 'refresh-$id',
        'session_id': 'session-$id',
        'expires_in': 3600,
      },
    );
    when(() => api.currentAccessToken).thenReturn('access-$id');
    when(
      () =>
          api.postVoidDetached('/user/auth/logout', accessToken: 'access-$id'),
    ).thenAnswer((_) async {});
    final result = await sl<AuthRepository>().login(
      LoginParams(
        email: '$id@example.org',
        password: 'test',
        deviceName: 'Test',
        deviceType: 'android',
        deviceId: 'Test',
      ),
    );
    expect(result.isRight(), true);
    expect(prefs.getString(StorageKeys.currentUserId), id);
  }

  final photo = {
    'id': 'photo-A',
    'event_id': 'event-A',
    'created_at': '2026-01-01',
  };

  final bytes = File('test/golden/fixtures/p1.jpg').readAsBytesSync();

  Future<void> logoutFromProfile() async {
    final account = sl<AccountBloc>();
    final loggedOut = account.stream.firstWhere((s) => s is AccountLoggedOut);
    account.add(LogoutRequested());
    await loggedOut;
    await account.close();
  }

  test(
    'shared logout removes private files and leaves saved copies alone',
    () async {
      await login('A');
      final saved = File('${root.path}/saved-photo.jpg')
        ..writeAsBytesSync(bytes);
      final cache = sl<PhotoCacheService>();
      final path = await cache.saveToCache('private', bytes);
      expect(File(path).existsSync(), true);
      expect((await sl<LogoutUseCase>()(NoParams())).isRight(), true);
      expect(File(path).existsSync(), false);
      expect(await cache.getCachedPath('private'), isNull);
      expect(saved.readAsBytesSync(), bytes);
    },
  );

  test('same member can reload a deleted file after signing back in', () async {
    await login('A');
    when(() => api.getBytes(any())).thenAnswer((_) async => bytes);
    final path = await PhotoThumb.resolve('reload');
    expect(File(path!).existsSync(), true);
    await logoutFromProfile();
    // Also allow the old background deletion to finish before signing back in.
    await sl<PhotoCacheService>().clearCache();
    expect(File(path).existsSync(), false);
    await login('A');
    final again = await PhotoThumb.resolve('reload');
    expect(File(again!).existsSync(), true);
    verify(() => api.getBytes(any())).called(2);
  });

  test('offline gallery cannot return the previous member\'s photos', () async {
    await login('A');
    final gallery = sl<PhotoRepository>();
    when(() => api.get(any())).thenAnswer((_) async => [photo]);
    expect((await gallery.getMyPhotos()).isRight(), true);
    when(() => api.get(any())).thenThrow(const NetworkFailure());
    expect((await gallery.getMyPhotos()).isRight(), true);
    await logoutFromProfile();
    await login('B');
    expect((await gallery.getMyPhotos()).isLeft(), true);
    expect(prefs.getString('language'), 'fr');
    expect(prefs.getBool('seenOnboarding'), true);
    expect(prefs.getString('cached_notifications'), 'keep');
  });

  test('offline event lists are cleared for every cached event', () async {
    await login('A');
    final gallery = sl<PhotoRepository>();
    const events = ['event-A', 'event-B'];
    for (final event in events) {
      when(() => api.get(any())).thenAnswer(
        (_) async => {
          'items': [
            {...photo, 'event_id': event},
          ],
          'total': 1,
        },
      );
      expect((await gallery.getEventPhotos(eventId: event)).isRight(), true);
    }
    when(() => api.get(any())).thenThrow(const NetworkFailure());
    for (final event in events) {
      expect((await gallery.getEventPhotos(eventId: event)).isRight(), true);
    }
    await logoutFromProfile();
    await login('B');
    for (final event in events) {
      expect((await gallery.getEventPhotos(eventId: event)).isLeft(), true);
    }
  });

  testWidgets(
    'logout evicts unresized previews but keeps unrelated images',
    (tester) async {
      await login('A');
      when(() => api.get(any())).thenAnswer((_) async => [photo]);
      when(() => api.getBytes(any())).thenAnswer((_) async => bytes);
      final path = await tester.runAsync(() => PhotoThumb.resolve('photo-A'));
      expect(File(path!).existsSync(), true);
      final preview = FileImage(File(path));
      final other = MemoryImage(bytes);
      await tester.pumpWidget(
        MaterialApp(
          home: Stack(
            children: [
              const GalleryScreen(),
              Image(image: preview, width: 10, height: 10),
              Image(image: other, width: 10, height: 10),
            ],
          ),
        ),
      );
      final raw = find.descendant(
        of: find.byType(PhotoThumb),
        matching: find.byType(RawImage),
      );
      for (var i = 0; i < 50; i++) {
        await tester.pump(const Duration(milliseconds: 100));
        if (raw.evaluate().isNotEmpty &&
            tester.widget<RawImage>(raw).image != null &&
            imageCache.containsKey(preview) &&
            imageCache.containsKey(other)) {
          break;
        }
        await tester.runAsync(
          () async => Future<void>.delayed(const Duration(milliseconds: 20)),
        );
      }
      expect(tester.widget<RawImage>(raw).image, isNotNull);
      final widget = tester.widget<Image>(
        find.descendant(
          of: find.byType(PhotoThumb),
          matching: find.byType(Image),
        ),
      );
      final key = await widget.image.obtainKey(ImageConfiguration.empty);
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pump();
      expect(key, isNot(preview));
      expect(imageCache.containsKey(key), true);
      expect(imageCache.containsKey(preview), true);
      expect(imageCache.containsKey(other), true);
      await tester.runAsync(logoutFromProfile);
      expect(imageCache.containsKey(preview), false);
      expect(imageCache.containsKey(other), true);
      expect(File(path).existsSync(), false);
    },
  );
}
