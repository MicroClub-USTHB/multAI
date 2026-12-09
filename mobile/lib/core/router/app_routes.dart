abstract class AppRoutes {
  // ───────────────────────────────────────────────────────────────────────────
  static const String onboarding = '/onboarding';
  static const String splash = '/';
  // ── Auth ───────────────────────────────────────────────────────────────────
  static const String login = '/login';
  static const String register = '/register';
  static const String forgotPassword = '/forgot-password';
  static const String resetPassword = '/reset-password';

  // ── Home shell ─────────────────────────────────────────────────────────────
  static const String home = '/home';
  static const String events = '/home/events';
  static const String eventGrid = '/home/event-grid';
  static const String gallery = '/home/gallery';
  static const String account = '/home/account';

  // ── Face enrollment ────────────────────────────────────────────────────────
  static const String faceEnrollment = '/face-enrollment';
  static const String photoApproval = '/photo-approval';
  static const String notifications = '/home/notifications';

  // ── Backup & Albums ──────────────────────────────────────────────────────
  static const String backup = '/backup';
  static const String albums = '/albums';
  static const String albumDetail = '/album-detail';
}
