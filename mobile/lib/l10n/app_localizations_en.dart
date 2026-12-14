// ignore: unused_import
import 'package:intl/intl.dart' as intl;
import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for English (`en`).
class AppLocalizationsEn extends AppLocalizations {
  AppLocalizationsEn([String locale = 'en']) : super(locale);

  @override
  String get theme => 'Theme';

  @override
  String get languages => 'Languages';

  @override
  String get chooseYourLanguage => 'Choose your language';

  @override
  String get english => 'English';

  @override
  String get french => 'French';

  @override
  String get arabic => 'Arabic';

  @override
  String get editName => 'Edit Name';

  @override
  String get yourName => 'Your name';

  @override
  String get cancel => 'Cancel';

  @override
  String get save => 'Save';

  @override
  String get clearImageCache => 'Clear Image Cache';

  @override
  String get clearImageCacheDescription =>
      'This will remove all cached photos from your device. Images will need to be re-downloaded when viewed again.';

  @override
  String get clear => 'Clear';

  @override
  String get freeUpStorage => 'Free up storage space';

  @override
  String get clearingCache => 'Clearing cache...';

  @override
  String freedStorage(Object storage, Object files) {
    return 'Freed $storage ($files files)';
  }

  @override
  String get light => 'Light';

  @override
  String get dark => 'Dark';

  @override
  String get systemDefault => 'System default';

  @override
  String get chooseTheme => 'Choose dark or light theme';

  @override
  String get accountSettings => 'ACCOUNT SETTINGS';

  @override
  String get privacySecurity => 'Privacy & Security';

  @override
  String get privacySecurityDescription => 'Password, 2FA, and data sharing';

  @override
  String get support => 'SUPPORT';

  @override
  String get helpCenter => 'Help Center';

  @override
  String get deleteAccount => 'Delete Account';

  @override
  String get deleteAccountConfirmation =>
      'Are you sure you want to delete this account? This action cannot be undone.';

  @override
  String get logout => 'Logout';

  @override
  String get home => 'HOME';

  @override
  String get gallery => 'GALLERY';

  @override
  String get event => 'EVENT';

  @override
  String get account => 'ACCOUNT';

  @override
  String get navHome => 'Home';

  @override
  String get navEvents => 'Events';

  @override
  String get navGallery => 'Gallery';

  @override
  String get navProfile => 'Profile';

  @override
  String get eventsTitle => 'MultiAi Events';

  @override
  String get eventJoinedSuccess => 'Successfully joined event!';

  @override
  String get cachedDataMessage =>
      'Showing cached data. Connect to the internet to see the latest.';

  @override
  String get joinNewEvent => 'Join New Event';

  @override
  String get joinEventDescription =>
      'Have an invite? Enter the event code below to participate.';

  @override
  String get scanQrCode => 'Scan QR code';

  @override
  String get joinEvent => 'Join Event';

  @override
  String get activeEvents => 'Active Events';

  @override
  String ongoingEvents(Object count) {
    return '$count Ongoing';
  }

  @override
  String get noActiveEvents => 'No active events';

  @override
  String get joinEventToSeeHere => 'Join an event to see it here!';

  @override
  String get archivedEvents => 'Archived Events';

  @override
  String get noArchivedEvents => 'No archived events';

  @override
  String get archivedEventsEmpty => 'Your archived events will appear here.';

  @override
  String get galleryTitle => 'Gallery';

  @override
  String get allPhotos => 'All';

  @override
  String get soloPhotos => 'Solo';

  @override
  String get groupPhotos => 'Group';

  @override
  String get noPhotosYet => 'No photos yet';

  @override
  String get yourEvents => 'Your Events';

  @override
  String get scanEventQrCode => 'Scan Event QR Code';

  @override
  String get camera => 'Camera';

  @override
  String get galleryPicker => 'Gallery';

  @override
  String get previous => 'Previous';

  @override
  String get retry => 'Retry';

  @override
  String get noEventsYet => 'No events yet';

  @override
  String get pointCameraAtQrCode => 'Point your camera at the event QR code';

  @override
  String get skipOptionalPhotos => 'Skip optional photos';

  @override
  String get skip => 'Skip';

  @override
  String get completeEnrollment => 'Complete enrollment';

  @override
  String get uploadRequiredPhotosFirst => 'Upload required photos first';

  @override
  String get nextStep => 'Next step';

  @override
  String get complete => 'Complete';

  @override
  String get uploadRequired => 'Upload Required';

  @override
  String get next => 'Next';

  @override
  String get securityAlert => 'Security Alert';

  @override
  String get noInternetConnection => 'No Internet Connection';

  @override
  String get checkConnectionAndRetry =>
      'Please check your connection and try again.';

  @override
  String get previousStep => 'Previous step';

  @override
  String get preferences => 'PREFERENCES';

  @override
  String get appearance => 'Appearance';

  @override
  String get lightDarkMode => 'Light / Dark mode';

  @override
  String get language => 'Language';

  @override
  String get changeAppLanguage => 'Change app language';

  @override
  String get selectTheme => 'Select theme';

  @override
  String get selectLanguage => 'Select language';

  @override
  String get notifications => 'Notifications';

  @override
  String get manageAlertsAndActivity => 'Manage alerts and activity';

  @override
  String get backupPhotos => 'Backup Photos';

  @override
  String get downloadPhotosAsZip => 'Download all photos as a ZIP file';

  @override
  String get myAlbums => 'My Albums';

  @override
  String get organizePhotosIntoAlbums => 'Organize photos into albums';

  @override
  String get mcMember => 'mc-member';

  @override
  String get changeProfilePhoto => 'Change profile photo';

  @override
  String get photoUpdateFailed =>
      'Couldn\'t update your photo. Please try again.';

  @override
  String get welcomeBack => 'Welcome Back';

  @override
  String get authSubtitle => 'Your memories are just a click away';

  @override
  String get emailLabel => 'Email';

  @override
  String get emailHint => 'name@example.com';

  @override
  String get passwordLabel => 'Password';

  @override
  String get passwordHint => 'enter your password';

  @override
  String get logIn => 'Log in';

  @override
  String get dontHaveAccount => 'Don\'t have an account? ';

  @override
  String get signUp => 'Sign Up';

  @override
  String get joinTheAlbum => 'Join the album';

  @override
  String get fullNameLabel => 'Full Name';

  @override
  String get fullNameHint => 'Enter your full name';

  @override
  String get fullNameRequired => 'Full name is required';

  @override
  String get confirmPasswordLabel => 'Confirm password';

  @override
  String get confirmPasswordHint => 're-enter the same password';

  @override
  String get signUpAction => 'Sign up';

  @override
  String get alreadyHaveAccount => 'Already have an account? ';

  @override
  String get checkYourEmail => 'Check your email';

  @override
  String get otpSentSubtitle => 'We sent a 6-digit code to ';

  @override
  String get verify => 'Verify';

  @override
  String get resendCode => 'Resend code';

  @override
  String resendCodeCountdown(int seconds) {
    return 'Resend code (${seconds}s)';
  }

  @override
  String get wrongEmail => 'Wrong email? ';

  @override
  String get goBack => 'Go back';

  @override
  String get verifyYourEmail => 'Verify your email';

  @override
  String get otpEnterCodeSubtitle =>
      'Please enter the 6 digit code we sent to your email';

  @override
  String get otpIncorrectCode => 'Incorrect code. Please try again.';

  @override
  String get didntReceiveAnything => 'Didn\'t receive anything?';

  @override
  String get tryAgain => 'Try again';

  @override
  String get changeEmail => 'Change email';

  @override
  String get resendCodeQuestion => 'Resend code?';

  @override
  String get resendCodeModalPrefix =>
      'We\'ll send a new 6-digit verification code to ';

  @override
  String get resendCodeModalSuffix =>
      '.\nYour previous code may no longer work.';

  @override
  String get resendAction => 'Resend';

  @override
  String get codeSentTitle => 'Code sent';

  @override
  String get codeSentBody =>
      'A new verification code has been sent to your email address.';

  @override
  String get continueAction => 'Continue';

  @override
  String get couldntSendCodeTitle => 'Couldn\'t send code';

  @override
  String get couldntSendCodeBody =>
      'We couldn\'t send a new verification code to your email address. Please try again.';

  @override
  String get forgotPasswordTitle => 'Forgot password';

  @override
  String get forgotPasswordSubtitle =>
      'Enter your email address to receive a password reset code.';

  @override
  String get forgotPasswordEmailHelper =>
      'We\'ll send a 6-digit verification code to this email.';

  @override
  String get invalidEmailError => 'Please enter a valid email address';

  @override
  String get sendCode => 'Send code';

  @override
  String get backToLogin => 'Back to login';

  @override
  String get createNewPasswordTitle => 'Create new password';

  @override
  String get createNewPasswordSubtitle =>
      'Your new password must be different from previously used passwords';

  @override
  String get newPasswordLabel => 'New Password';

  @override
  String get passwordLengthHint => 'Password must have 8 to 16 characters.';

  @override
  String get confirmShortHint => 'confirm';

  @override
  String get passwordsDontMatch => 'Passwords don\'t match';

  @override
  String get resetPassword => 'Reset password';

  @override
  String get forgotPasswordLink => 'Forgot password?';

  @override
  String get rememberedIt => 'Remembered it?';

  @override
  String get passwordChangedTitle => 'Password changed';

  @override
  String get passwordChangedSubtitle =>
      'You were signed out everywhere. Log in with your new password.';

  @override
  String get changePasswordAction => 'Change password';

  @override
  String get enterNewPasswordHint => 'enter a new password';

  @override
  String resendCodeInSeconds(int seconds) {
    return 'Resend code in ${seconds}s';
  }

  @override
  String get strengthWeak => 'Weak';

  @override
  String get strengthFair => 'Fair';

  @override
  String get strengthGood => 'Good';

  @override
  String get strengthStrong => 'Strong';
}
