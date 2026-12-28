// ignore: unused_import
import 'package:intl/intl.dart' as intl;
import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for Arabic (`ar`).
class AppLocalizationsAr extends AppLocalizations {
  AppLocalizationsAr([String locale = 'ar']) : super(locale);

  @override
  String get theme => 'المظهر';

  @override
  String get languages => 'اللغات';

  @override
  String get chooseYourLanguage => 'اختر لغتك';

  @override
  String get english => 'الإنجليزية';

  @override
  String get french => 'الفرنسية';

  @override
  String get arabic => 'العربية';

  @override
  String get editName => 'تعديل الاسم';

  @override
  String get yourName => 'اسمك';

  @override
  String get cancel => 'إلغاء';

  @override
  String get save => 'حفظ';

  @override
  String get clearImageCache => 'مسح ذاكرة التخزين المؤقت للصور';

  @override
  String get clearImageCacheDescription =>
      'سيؤدي هذا إلى إزالة جميع الصور المخزنة مؤقتًا من جهازك. ستحتاج الصور إلى إعادة تنزيلها عند عرضها مرة أخرى.';

  @override
  String get clear => 'مسح';

  @override
  String get freeUpStorage => 'تحرير مساحة التخزين';

  @override
  String get clearingCache => 'جارٍ مسح ذاكرة التخزين المؤقت...';

  @override
  String freedStorage(Object storage, Object files) {
    return 'تم تحرير $storage ($files ملفات)';
  }

  @override
  String get light => 'فاتح';

  @override
  String get dark => 'داكن';

  @override
  String get systemDefault => 'إعداد النظام';

  @override
  String get chooseTheme => 'اختر مظهرًا فاتحًا أو داكنًا';

  @override
  String get accountSettings => 'إعدادات الحساب';

  @override
  String get privacySecurity => 'الخصوصية والأمان';

  @override
  String get privacySecurityDescription =>
      'كلمة المرور والمصادقة الثنائية ومشاركة البيانات';

  @override
  String get support => 'الدعم';

  @override
  String get helpCenter => 'مركز المساعدة';

  @override
  String get deleteAccount => 'حذف الحساب';

  @override
  String get deleteAccountConfirmation =>
      'هل أنت متأكد أنك تريد حذف هذا الحساب؟ لا يمكن التراجع عن هذا الإجراء.';

  @override
  String get logout => 'تسجيل الخروج';

  @override
  String get home => 'الرئيسية';

  @override
  String get gallery => 'المعرض';

  @override
  String get event => 'الفعالية';

  @override
  String get account => 'الحساب';

  @override
  String get navHome => 'الرئيسية';

  @override
  String get navEvents => 'الفعاليات';

  @override
  String get navGallery => 'المعرض';

  @override
  String get navProfile => 'الملف';

  @override
  String get eventsTitle => 'فعاليات MultiAi';

  @override
  String get eventJoinedSuccess => 'تم الانضمام إلى الفعالية بنجاح!';

  @override
  String get cachedDataMessage =>
      'يتم عرض البيانات المخزنة مؤقتًا. اتصل بالإنترنت لرؤية أحدث البيانات.';

  @override
  String get joinNewEvent => 'الانضمام إلى فعالية جديدة';

  @override
  String get joinEventDescription =>
      'لديك دعوة؟ أدخل رمز الفعالية أدناه للمشاركة.';

  @override
  String get scanQrCode => 'مسح رمز QR';

  @override
  String get joinEvent => 'الانضمام إلى الفعالية';

  @override
  String get activeEvents => 'الفعاليات النشطة';

  @override
  String ongoingEvents(Object count) {
    return '$count جارية';
  }

  @override
  String get noActiveEvents => 'لا توجد فعاليات نشطة';

  @override
  String get joinEventToSeeHere => 'انضم إلى فعالية لرؤيتها هنا!';

  @override
  String get archivedEvents => 'الفعاليات المؤرشفة';

  @override
  String get noArchivedEvents => 'لا توجد فعاليات مؤرشفة';

  @override
  String get archivedEventsEmpty => 'ستظهر فعالياتك المؤرشفة هنا.';

  @override
  String get galleryTitle => 'المعرض';

  @override
  String get allPhotos => 'الكل';

  @override
  String get soloPhotos => 'فردية';

  @override
  String get groupPhotos => 'جماعية';

  @override
  String get noPhotosYet => 'لا توجد صور بعد';

  @override
  String get yourEvents => 'فعالياتك';

  @override
  String get scanEventQrCode => 'مسح رمز QR للفعالية';

  @override
  String get camera => 'الكاميرا';

  @override
  String get galleryPicker => 'المعرض';

  @override
  String get previous => 'السابق';

  @override
  String get retry => 'إعادة المحاولة';

  @override
  String get noEventsYet => 'لا توجد فعاليات بعد';

  @override
  String get pointCameraAtQrCode => 'وجّه الكاميرا نحو رمز QR الخاص بالفعالية';

  @override
  String get skipOptionalPhotos => 'تخطي الصور الاختيارية';

  @override
  String get skip => 'تخطي';

  @override
  String get completeEnrollment => 'إكمال التسجيل';

  @override
  String get uploadRequiredPhotosFirst => 'قم بتحميل الصور المطلوبة أولًا';

  @override
  String get nextStep => 'الخطوة التالية';

  @override
  String get complete => 'إكمال';

  @override
  String get uploadRequired => 'التحميل مطلوب';

  @override
  String get next => 'التالي';

  @override
  String get securityAlert => 'تنبيه أمني';

  @override
  String get noInternetConnection => 'لا يوجد اتصال بالإنترنت';

  @override
  String get checkConnectionAndRetry =>
      'يُرجى التحقق من اتصالك والمحاولة مرة أخرى.';

  @override
  String get previousStep => 'الخطوة السابقة';

  @override
  String get preferences => 'التفضيلات';

  @override
  String get appearance => 'المظهر';

  @override
  String get lightDarkMode => 'الوضع الفاتح / الداكن';

  @override
  String get language => 'اللغة';

  @override
  String get changeAppLanguage => 'تغيير لغة التطبيق';

  @override
  String get selectTheme => 'اختر المظهر';

  @override
  String get selectLanguage => 'اختر اللغة';

  @override
  String get notifications => 'الإشعارات';

  @override
  String get manageAlertsAndActivity => 'إدارة التنبيهات والنشاط';

  @override
  String get backupPhotos => 'نسخ الصور احتياطيًا';

  @override
  String get downloadPhotosAsZip => 'تنزيل جميع الصور كملف ZIP';

  @override
  String get myAlbums => 'ألبوماتي';

  @override
  String get organizePhotosIntoAlbums => 'تنظيم الصور في ألبومات';

  @override
  String get mcMember => 'عضو mc';

  @override
  String get changeProfilePhoto => 'تغيير صورة الملف الشخصي';

  @override
  String get photoUpdateFailed => 'تعذر تحديث صورتك. حاول مرة أخرى.';

  @override
  String get welcomeBack => 'مرحبًا بعودتك';

  @override
  String get authSubtitle => 'ذكرياتك على بُعد نقرة واحدة';

  @override
  String get emailLabel => 'البريد الإلكتروني';

  @override
  String get emailHint => 'name@example.com';

  @override
  String get passwordLabel => 'كلمة المرور';

  @override
  String get passwordHint => 'أدخل كلمة المرور';

  @override
  String get logIn => 'تسجيل الدخول';

  @override
  String get dontHaveAccount => 'ليس لديك حساب؟ ';

  @override
  String get signUp => 'إنشاء حساب';

  @override
  String get joinTheAlbum => 'انضم إلى الألبوم';

  @override
  String get fullNameLabel => 'الاسم الكامل';

  @override
  String get fullNameHint => 'أدخل اسمك الكامل';

  @override
  String get fullNameRequired => 'الاسم الكامل مطلوب';

  @override
  String get confirmPasswordLabel => 'تأكيد كلمة المرور';

  @override
  String get confirmPasswordHint => 'أعد إدخال نفس كلمة المرور';

  @override
  String get signUpAction => 'إنشاء حساب';

  @override
  String get alreadyHaveAccount => 'لديك حساب بالفعل؟ ';

  @override
  String get checkYourEmail => 'تحقق من بريدك الإلكتروني';

  @override
  String get otpSentSubtitle => 'أرسلنا رمزًا مكونًا من 6 أرقام إلى ';

  @override
  String get verify => 'تحقق';

  @override
  String get resendCode => 'إعادة إرسال الرمز';

  @override
  String resendCodeCountdown(int seconds) {
    return 'إعادة إرسال الرمز ($secondsث)';
  }

  @override
  String get wrongEmail => 'بريد إلكتروني خاطئ؟ ';

  @override
  String get goBack => 'رجوع';

  @override
  String get verifyYourEmail => 'تحقق من بريدك الإلكتروني';

  @override
  String get otpEnterCodeSubtitle =>
      'يُرجى إدخال الرمز المكوّن من 6 أرقام الذي أرسلناه إلى بريدك الإلكتروني';

  @override
  String get otpIncorrectCode => 'رمز غير صحيح. يُرجى المحاولة مرة أخرى.';

  @override
  String get didntReceiveAnything => 'لم تتلقَ أي شيء؟';

  @override
  String get tryAgain => 'حاول مرة أخرى';

  @override
  String get changeEmail => 'تغيير البريد الإلكتروني';

  @override
  String get resendCodeQuestion => 'إعادة إرسال الرمز؟';

  @override
  String get resendCodeModalPrefix =>
      'سنرسل رمز تحقق جديدًا مكوّنًا من 6 أرقام إلى ';

  @override
  String get resendCodeModalSuffix => '.\nقد لا يعمل رمزك السابق بعد الآن.';

  @override
  String get resendAction => 'إعادة إرسال';

  @override
  String get codeSentTitle => 'تم إرسال الرمز';

  @override
  String get codeSentBody =>
      'تم إرسال رمز تحقق جديد إلى عنوان بريدك الإلكتروني.';

  @override
  String get continueAction => 'متابعة';

  @override
  String get couldntSendCodeTitle => 'تعذّر إرسال الرمز';

  @override
  String get couldntSendCodeBody =>
      'لم نتمكن من إرسال رمز تحقق جديد إلى عنوان بريدك الإلكتروني. يُرجى المحاولة مرة أخرى.';

  @override
  String get forgotPasswordTitle => 'نسيت كلمة المرور';

  @override
  String get forgotPasswordSubtitle =>
      'أدخل عنوان بريدك الإلكتروني لتلقي رمز إعادة تعيين كلمة المرور.';

  @override
  String get forgotPasswordEmailHelper =>
      'سنرسل رمز تحقق مكوّنًا من 6 أرقام إلى هذا البريد الإلكتروني.';

  @override
  String get invalidEmailError => 'يُرجى إدخال عنوان بريد إلكتروني صالح';

  @override
  String get sendCode => 'إرسال الرمز';

  @override
  String get backToLogin => 'العودة إلى تسجيل الدخول';

  @override
  String get createNewPasswordTitle => 'إنشاء كلمة مرور جديدة';

  @override
  String get createNewPasswordSubtitle =>
      'يجب أن تكون كلمة المرور الجديدة مختلفة عن كلمات المرور السابقة';

  @override
  String get newPasswordLabel => 'كلمة المرور الجديدة';

  @override
  String get passwordLengthHint =>
      'يجب أن تتكون كلمة المرور من 8 إلى 16 حرفًا.';

  @override
  String get confirmShortHint => 'تأكيد';

  @override
  String get passwordsDontMatch => 'كلمات المرور غير متطابقة';

  @override
  String get resetPassword => 'إعادة تعيين كلمة المرور';

  @override
  String get forgotPasswordLink => 'نسيت كلمة المرور؟';

  @override
  String get rememberedIt => 'تذكرتها؟';

  @override
  String get passwordChangedTitle => 'تم تغيير كلمة المرور';

  @override
  String get passwordChangedSubtitle =>
      'تم تسجيل خروجك من جميع الأجهزة. سجّل الدخول بكلمة المرور الجديدة.';

  @override
  String get changePasswordAction => 'تغيير كلمة المرور';

  @override
  String get enterNewPasswordHint => 'أدخل كلمة مرور جديدة';

  @override
  String resendCodeInSeconds(int seconds) {
    return 'إعادة الإرسال خلال $secondsث';
  }

  @override
  String get strengthWeak => 'ضعيفة';

  @override
  String get strengthFair => 'متوسطة';

  @override
  String get strengthGood => 'جيدة';

  @override
  String get strengthStrong => 'قوية';
}
