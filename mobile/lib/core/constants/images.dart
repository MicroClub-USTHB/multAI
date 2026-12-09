class AppImages {
  static const String assetsPath = 'assets';
  static const String imagesPath = '$assetsPath/images';
  static const String iconsPath = '$assetsPath/icons';
  static const String mascotPath = '$imagesPath/mascot';
  static const String onboardingPath = '$imagesPath/onboarding';

  // Existing images
  static const String mcLogoWhite = '$imagesPath/MC_white.png';

  // MultiAI cloud mascot variations (transparent @3x PNGs from Figma)
  static const String mascotDefault = '$mascotPath/mascot_default.png';
  static const String mascotLookLeft = '$mascotPath/mascot_look_left.png';
  static const String mascotLookRight = '$mascotPath/mascot_look_right.png';
  static const String mascotLookUp = '$mascotPath/mascot_look_up.png';
  static const String mascotLookDown = '$mascotPath/mascot_look_down.png';
  static const String mascotSad = '$mascotPath/mascot_sad.png';
  static const String mascotMask = '$mascotPath/mascot_mask.png';
  static const String mascotShadow = '$mascotPath/mascot_shadow.png';
  static const String mascotGlasses = '$mascotPath/mascot_glasses.png';

  /// Pool of all available onboarding images.
  /// Add new entries here when you drop images into [onboardingPath].
  static const List<String> onboardingImages = [
    '$onboardingPath/1.webp',
    '$onboardingPath/2.webp',
    '$onboardingPath/3.webp',
    '$onboardingPath/4.webp',
    '$onboardingPath/5.webp',
    '$onboardingPath/6.webp',
    '$onboardingPath/7.webp',
    '$onboardingPath/8.webp',
    '$onboardingPath/9.webp',
    '$onboardingPath/10.webp',
    '$onboardingPath/11.webp',
    '$onboardingPath/12.webp',
    '$onboardingPath/13.webp',
  ];
}
