import 'dart:io';

import 'package:bloc_test/bloc_test.dart';
import 'package:flutter/material.dart';
import 'package:flutter/rendering.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:multai_mobile/core/design/photo_thumb.dart';
import 'package:multai_mobile/core/design/theme.dart';
import 'package:multai_mobile/core/widgets/app_bottom_nav_bar.dart';
import 'package:multai_mobile/features/account/presentation/screens/account_screen.dart';
import 'package:multai_mobile/features/auth/presentation/screens/register/register_page.dart';
import 'package:multai_mobile/features/auth/presentation/widgets/auth_kit.dart';
import 'package:multai_mobile/features/events/domain/entities/event_entity.dart';
import 'package:multai_mobile/features/events/presentation/screens/event_detail_screen.dart';
import 'package:multai_mobile/features/events/presentation/screens/events_screen.dart';
import 'package:multai_mobile/features/events/presentation/widgets/event_folder.dart';
import 'package:multai_mobile/features/face_enrollment/presentation/bloc/face_enrollment_bloc.dart';
import 'package:multai_mobile/features/face_enrollment/presentation/screens/face_enrollment_screen.dart';
import 'package:multai_mobile/features/gallery/domain/entities/photo_entity.dart';
import 'package:multai_mobile/features/gallery/presentation/screens/gallery_screen.dart';
import 'package:multai_mobile/features/home/presentation/screens/home_screen.dart';
import 'package:multai_mobile/features/member/data/member_models.dart';
import 'package:multai_mobile/features/member/presentation/backup_sheet.dart';
import 'package:multai_mobile/features/member/presentation/collections_screens.dart';
import 'package:multai_mobile/features/member/presentation/uploads_screen.dart';
import 'package:multai_mobile/features/notifications/domain/entities/notification_entity.dart';
import 'package:multai_mobile/features/notifications/presentation/screens/notifications_screen.dart';
import 'package:multai_mobile/features/onboarding/presentation/screens/onboarding_screen.dart';
import 'package:multai_mobile/features/photo_approval/domain/entities/photo_approval_entity.dart';
import 'package:multai_mobile/features/photo_approval/presentation/screens/photo_approval_page.dart';
import 'package:multai_mobile/features/photo_approval/presentation/screens/widgets/removal_request_sheet.dart';
import 'package:multai_mobile/features/splash/presentation/pages/splash_screen.dart';

import 'golden_helper.dart';

class _MockEnrollBloc extends MockBloc<FaceEnrollmentEvent, FaceEnrollmentState> implements FaceEnrollmentBloc {}

final _now = DateTime(2026, 12, 8, 18);

/// Sample photos p1..p6 (test/golden/fixtures) stand in for the API.
String _fixture(String id) => '${Directory.current.path}/test/golden/fixtures/${id.replaceAll(RegExp('[^p0-9]'), '')}.jpg';

PhotoEntity _photo(int i, {int faces = 1, bool fav = false, bool public = false}) => PhotoEntity(
  id: 'p${(i - 1) % 6 + 1}',
  eventId: 'e1',
  visibility: public ? PhotoVisibility.public : PhotoVisibility.private,
  status: PhotoStatus.approved,
  createdAt: _now,
  faceCount: faces,
  isFavorite: fav,
);

final _photos = [
  for (var i = 1; i <= 8; i++) _photo(i, faces: i.isEven ? 3 : 1, fav: i == 2, public: i % 3 == 0),
];

EventEntity _event(String id, String name, {String? color, String type = 'internal', int photos = 24, String status = 'scheduled', int daysAgo = 10}) => EventEntity(
  id: id,
  name: name,
  eventDate: _now.subtract(Duration(days: daysAgo)),
  endDate: _now.subtract(Duration(days: daysAgo - 1)),
  status: status,
  joinedAt: _now,
  logoColor: color,
  eventType: type,
  photoCount: photos,
);

final _events = [
  _event('e1', 'Robotics Day', color: '#16A34A', photos: 48, daysAgo: 0),
  _event('e2', 'Micro Club Hackathon', color: '#F97316', photos: 132, daysAgo: 5),
  _event('e3', 'Welcome Day', type: 'external', photos: 76, daysAgo: 30),
  _event('e4', 'AI Summit', color: '#7C3AED', type: 'external', photos: 19, daysAgo: 60),
  _event('e5', 'Gaming Night', photos: 54, status: 'archived', daysAgo: 90),
  _event('e6', 'Workshop Flutter', color: '#0EA5E9', photos: 31, daysAgo: 120),
];

NotificationEntity _notif(String id, String type, {bool read = false, int hoursAgo = 1, Map<String, dynamic> payload = const {}}) => NotificationEntity(
  id: id,
  type: NotificationTypeX.fromString(type),
  rawType: type,
  payload: payload,
  readAt: read ? _now : null,
  createdAt: _now.subtract(Duration(hours: hoursAgo)),
);

/// The page with the floating tab bar over it, like the app shell.
Widget _tabs(int index, Widget page) => Scaffold(
  extendBody: true,
  body: page,
  bottomNavigationBar: AppBottomNavBar(currentIndex: index, onTap: (_) {}),
);

void main() {
  setUpAll(() async {
    await loadFigmaFonts();
    PhotoThumb.loader = (id, size) async => _fixture(id);
    EventFolder.coverLoader = (eventId) async => switch (eventId) {
      'e1' => ['p1', 'p2'],
      'e2' => ['p3', 'p4'],
      'e3' => ['p5', 'p6'],
      'e4' => ['p2', 'p5'],
      'e5' => ['p6', 'p1'],
      _ => ['p4', 'p3'],
    };
  });

  Future<void> shot(WidgetTester tester, String name, Widget child, {ThemeData? theme}) async {
    await pumpFigmaFrame(tester, child, theme: theme);
    await expectLater(find.byWidget(child), matchesGoldenFile('goldens/$name.png'));
  }

  testWidgets('home', (t) => shot(t, 'home', _tabs(0, HomeView(code: TextEditingController(), unread: 3, pendingApprovals: 1, onJoin: () {}, onScan: () {}, onBell: () {}))));

  testWidgets('home dark', (t) => shot(
    t,
    'home-dark',
    _tabs(0, HomeView(code: TextEditingController(), onJoin: () {}, onScan: () {}, onBell: () {})),
    theme: MTheme.dark,
  ));

  testWidgets('events', (t) => shot(
    t,
    'events',
    _tabs(1, EventsView(events: _events, onRetry: () {}, onRefresh: () async {}, onOpen: (_) {}, onJoin: () {})),
  ));

  testWidgets('events empty', (t) => shot(
    t,
    'events-empty',
    _tabs(1, EventsView(events: const [], onRetry: () {}, onRefresh: () async {}, onOpen: (_) {}, onJoin: () {})),
  ));

  testWidgets('event detail', (t) => shot(
    t,
    'event',
    _tabs(1, EventDetailView(event: _events[0], loader: (o, l) async => o == 0 ? _photos : const [], onBack: () {})),
  ));

  testWidgets('gallery', (t) => shot(
    t,
    'gallery',
    _tabs(
      2,
      PhotoListPage(
        title: 'Gallery',
        loader: (o, l) async => o == 0 ? _photos : const [],
        countLabel: (n, more) => '$n photos of you',
        emptyTitle: 'No photos',
      ),
    ),
  ));

  testWidgets('albums', (t) => shot(
    t,
    'albums',
    _tabs(
      3,
      AlbumsScreen(
        loader: () async => [
          MemberAlbum(id: 'a1', name: 'Best of 2026', createdAt: _now, photoCount: 12, coverPhotoIds: const ['p1', 'p2', 'p3', 'p4']),
          MemberAlbum(id: 'a2', name: 'Hackathon team', createdAt: _now, photoCount: 5, coverPhotoIds: const ['p5']),
          MemberAlbum(id: 'a3', name: 'Empty one', createdAt: _now),
        ],
      ),
    ),
  ));

  testWidgets('notifications', (t) => shot(
    t,
    'notifications',
    NotificationsView(
      now: _now,
      items: [
        _notif('n1', 'photo_approval', payload: {'photo_id': 'p3', 'event_name': 'Robotics Day', 'event_logo_color': '#16A34A'}),
        _notif('n2', 'face_match', hoursAgo: 3, payload: {'event_name': 'Micro Club Hackathon'}),
        _notif('n3', 'personal_upload_added', hoursAgo: 26, payload: {'event_name': 'Welcome Day'}),
        _notif('n4', 'group_photo_removed', read: true, hoursAgo: 80),
      ],
      onRetry: () {},
      onRefresh: () async {},
      onBack: () {},
      onOpen: (_) {},
      onApprove: (_) {},
      onApproveAll: (_) {},
      onMarkAllRead: () {},
    ),
  ));

  testWidgets('approvals', (t) => shot(
    t,
    'approvals',
    ApprovalsView(
      pending: const [
        PhotoApprovalEntity(id: 'x1', photoId: 'p4', decision: ApprovalDecision.pending),
        PhotoApprovalEntity(id: 'x2', photoId: 'p2', decision: ApprovalDecision.pending),
      ],
      history: const [],
      onBack: () {},
      onRefresh: () async {},
      onAccept: (_) {},
      onReject: (_) {},
      onApproveAll: () {},
    ),
  ));

  for (final width in [320.0, 360.0, 393.0, 430.0]) {
    testWidgets('approval labels are whole at $width', (t) async {
      await t.runAsync(loadFigmaFonts);
      await pumpFigmaFrame(
        t,
        ApprovalsView(
          pending: const [PhotoApprovalEntity(id: 'x1', photoId: 'p4', decision: ApprovalDecision.pending)],
          history: const [PhotoApprovalEntity(id: 'x2', photoId: 'p2', decision: ApprovalDecision.rejected)],
          onBack: () {},
          onRefresh: () async {},
          onAccept: (_) {},
          onReject: (_) {},
          onApproveAll: () {},
        ),
        size: Size(width, 1100),
      );
      for (final label in ['Request removal', 'Accept']) {
        expect(t.renderObject<RenderParagraph>(find.text(label)).didExceedMaxLines, isFalse, reason: label);
      }
      expect(t.takeException(), isNull);
    });
  }

  testWidgets('removal request', (t) => shot(
    t,
    'removal-request',
    const Scaffold(body: SafeArea(child: Padding(padding: EdgeInsets.all(16), child: RemovalRequestForm()))),
  ));

  Widget profile({bool dark = false}) => _tabs(
    3,
    ProfileView(
      name: 'Wail Bentafat',
      email: 'member@example.com',
      dark: dark,
      joinedEvents: 6,
      pendingApprovals: 2,
      prefs: const MemberPreferences(autoApproveGroupPhotos: true),
      cacheSize: '84 MB',
      onTheme: (_) {},
      onAvatar: () {},
      onEdit: () {},
      onApprovals: () {},
      onFavorites: () {},
      onAlbums: () {},
      onUploads: () {},
      onBackup: () {},
      onAutoApprove: (_) {},
      onNotifications: () {},
      onAllNotifications: () {},
      onLanguage: () {},
      onRetakeFace: () {},
      onClearCache: () {},
      onLogout: () {},
    ),
  );

  testWidgets('profile', (t) => shot(t, 'profile', profile()));
  testWidgets('profile dark', (t) => shot(t, 'profile-dark', profile(dark: true), theme: MTheme.dark));

  testWidgets('uploads', (t) => shot(
    t,
    'uploads',
    _tabs(
      3,
      UploadsScreen(
        loader: () async => [
          MemberUpload(id: 'u1', eventId: 'e1', eventName: 'Robotics Day', filename: 'IMG_2041.jpg', status: MemberUploadStatus.pending, createdAt: _now),
          MemberUpload(id: 'u2', eventId: 'e2', eventName: 'Micro Club Hackathon', filename: 'IMG_1880.jpg', status: MemberUploadStatus.approved, photoId: 'p3', createdAt: _now),
          MemberUpload(id: 'u3', eventId: 'e2', eventName: 'Micro Club Hackathon', filename: 'IMG_1881.jpg', status: MemberUploadStatus.rejected, rejectionReason: 'Blurry photo', createdAt: _now),
        ],
      ),
    ),
  ));

  testWidgets('backup', (t) => shot(t, 'backup', const Scaffold(body: SafeArea(child: Padding(padding: EdgeInsets.all(16), child: BackupPanel())))));

  testWidgets('register', (t) => shot(
    t,
    'register',
    RegisterView(
      name: TextEditingController(),
      email: TextEditingController(),
      password: TextEditingController(text: 'Passw0rd'),
      confirm: TextEditingController(),
      onSubmit: () {},
      onLogin: () {},
    ),
  ));

  testWidgets('otp', (t) => shot(t, 'otp', OtpStep(email: 'member@example.com', onVerify: (_) {}, onResend: () async {}, onBack: () {})));

  testWidgets('onboarding', (t) => shot(t, 'onboarding', OnboardingView(onDone: () {})));

  testWidgets('splash', (t) => shot(t, 'splash', const SplashView()));

  testWidgets('enroll tips', (t) async {
    final bloc = _MockEnrollBloc();
    whenListen(bloc, const Stream<FaceEnrollmentState>.empty(), initialState: const FaceEnrollmentState());
    await shot(t, 'enroll-tips', BlocProvider<FaceEnrollmentBloc>.value(value: bloc, child: const FaceEnrollmentScreen()));
  });

  testWidgets('enroll verification', (t) async {
    final bloc = _MockEnrollBloc();
    whenListen(bloc, const Stream<FaceEnrollmentState>.empty(), initialState: const FaceEnrollmentState());
    await shot(t, 'enroll-verify', BlocProvider<FaceEnrollmentBloc>.value(value: bloc, child: const FaceEnrollmentScreen(startReady: true)));
  });
}
