/// Paths to SVG icons exported directly from the Figma MultiAI design system.
///
/// Render with `SvgPicture.asset(AppIcons.<name>)` from `package:flutter_svg`.
abstract class AppIcons {
  AppIcons._();

  static const String _base = 'assets/icons/figma';

  // Bottom navigation bar icons.
  static const String navHome = '$_base/nav_home.svg';
  static const String navHomeFilled = '$_base/nav_home_filled.svg';
  static const String navEvents = '$_base/nav_events.svg';
  static const String navGallery = '$_base/nav_gallery.svg';
  static const String navProfile = '$_base/nav_profile.svg';

  // Home & join event icons.
  static const String link = '$_base/link.svg';
  static const String qrScan = '$_base/qr_scan.svg';
  static const String bell = '$_base/bell.svg';

  // Events & gallery actions.
  static const String search = '$_base/search.svg';
  static const String filter = '$_base/filter.svg';
  static const String upload = '$_base/upload.svg';
  static const String camera = '$_base/camera.svg';
  static const String calendar = '$_base/calendar.svg';
  static const String folderPlus = '$_base/folder_plus.svg';
  static const String heart = '$_base/heart.svg';
  static const String download = '$_base/download.svg';
  static const String trash = '$_base/trash.svg';
  static const String ellipsisVertical = '$_base/ellipsis_vertical.svg';
  static const String penLine = '$_base/pen_line.svg';
  static const String close = '$_base/close.svg';

  // Account & settings icons.
  static const String back = '$_base/back.svg';
  static const String sun = '$_base/sun.svg';
  static const String moon = '$_base/moon.svg';
  static const String folders = '$_base/folders.svg';
  static const String star = '$_base/star.svg';
  static const String save = '$_base/save.svg';
  static const String cloudDownload = '$_base/cloud_download.svg';
  static const String cloudUpload = '$_base/cloud_upload.svg';
  static const String checkCheck = '$_base/check_check.svg';
  static const String loaderCircle = '$_base/loader_circle.svg';
  static const String language = '$_base/language.svg';
  static const String logout = '$_base/logout.svg';

  // Auth, forms, status & chevrons.
  static const String mail = '$_base/mail.svg';
  static const String eye = '$_base/eye.svg';
  static const String alertCircle = '$_base/alert_circle.svg';
  static const String checkCircle = '$_base/check_circle.svg';
  static const String errorCircle = '$_base/error_circle.svg';
  static const String send = '$_base/send.svg';
  static const String check = '$_base/check.svg';
  static const String chevronRight = '$_base/chevron_right.svg';
  static const String chevronDown = '$_base/chevron_down.svg';
  static const String chevronUp = '$_base/chevron_up.svg';
  static const String chevronsUpDown = '$_base/chevrons_up_down.svg';

  // Decorative brand accents.
  static const String questionMarks = '$_base/question_marks.svg';
  static const String sparkleLeft = '$_base/sparkle_left.svg';
  static const String sparkleRight = '$_base/sparkle_right.svg';
}
