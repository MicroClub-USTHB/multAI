abstract class AppRoutes {
  // ───────────────────────────────────────────────────────────────────────────
  static const String onboarding = '/onboarding';
  static const String splash = '/';
  // ── Auth ───────────────────────────────────────────────────────────────────
  static const String login = '/login';
  static const String register = '/register';
  static const String forgotPassword = '/forgot-password';

  // ── Home shell ─────────────────────────────────────────────────────────────
  static const String home = '/home';
  static const String events = '/home/events';

  /// One event (its id); the route is [eventDetailPath].
  static String eventDetail(String id) => '/home/events/$id';
  static const String eventDetailPath = ':id';
  static const String gallery = '/home/gallery';
  static const String account = '/home/account';

  // ── Face enrollment ────────────────────────────────────────────────────────
  static const String faceEnrollment = '/face-enrollment';
  static const String photoApproval = '/photo-approval';
  static const String notifications = '/home/notifications';

  // ── Backup & Albums ──────────────────────────────────────────────────────
  static const String albums = '/home/albums';
  static const String albumDetail = '/home/album';
  static const String favorites = '/home/favorites';
  static const String uploads = '/home/uploads';

}
