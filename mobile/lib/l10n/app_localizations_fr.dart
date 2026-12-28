// ignore: unused_import
import 'package:intl/intl.dart' as intl;
import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for French (`fr`).
class AppLocalizationsFr extends AppLocalizations {
  AppLocalizationsFr([String locale = 'fr']) : super(locale);

  @override
  String get theme => 'Thème';

  @override
  String get languages => 'Langues';

  @override
  String get chooseYourLanguage => 'Choisissez votre langue';

  @override
  String get english => 'Anglais';

  @override
  String get french => 'Français';

  @override
  String get arabic => 'Arabe';

  @override
  String get editName => 'Modifier le nom';

  @override
  String get yourName => 'Votre nom';

  @override
  String get cancel => 'Annuler';

  @override
  String get save => 'Enregistrer';

  @override
  String get clearImageCache => 'Vider le cache des images';

  @override
  String get clearImageCacheDescription =>
      'Cela supprimera toutes les photos mises en cache de votre appareil. Les images devront être téléchargées à nouveau lorsqu\'elles seront consultées.';

  @override
  String get clear => 'Vider';

  @override
  String get freeUpStorage => 'Libérer de l\'espace de stockage';

  @override
  String get clearingCache => 'Nettoyage du cache...';

  @override
  String freedStorage(Object storage, Object files) {
    return '$storage libérés ($files fichiers)';
  }

  @override
  String get light => 'Clair';

  @override
  String get dark => 'Sombre';

  @override
  String get systemDefault => 'Par défaut du système';

  @override
  String get chooseTheme => 'Choisissez un thème clair ou sombre';

  @override
  String get accountSettings => 'PARAMÈTRES DU COMPTE';

  @override
  String get privacySecurity => 'Confidentialité et sécurité';

  @override
  String get privacySecurityDescription =>
      'Mot de passe, 2FA et partage des données';

  @override
  String get support => 'ASSISTANCE';

  @override
  String get helpCenter => 'Centre d\'aide';

  @override
  String get deleteAccount => 'Supprimer le compte';

  @override
  String get deleteAccountConfirmation =>
      'Êtes-vous sûr de vouloir supprimer ce compte ? Cette action est irréversible.';

  @override
  String get logout => 'Se déconnecter';

  @override
  String get home => 'ACCUEIL';

  @override
  String get gallery => 'GALERIE';

  @override
  String get event => 'ÉVÉNEMENT';

  @override
  String get account => 'COMPTE';

  @override
  String get navHome => 'Accueil';

  @override
  String get navEvents => 'Événements';

  @override
  String get navGallery => 'Galerie';

  @override
  String get navProfile => 'Profil';

  @override
  String get eventsTitle => 'Événements MultiAi';

  @override
  String get eventJoinedSuccess => 'Événement rejoint avec succès !';

  @override
  String get cachedDataMessage =>
      'Affichage des données en cache. Connectez-vous à Internet pour voir les dernières données.';

  @override
  String get joinNewEvent => 'Rejoindre un nouvel événement';

  @override
  String get joinEventDescription =>
      'Vous avez une invitation ? Entrez le code de l\'événement ci-dessous pour participer.';

  @override
  String get scanQrCode => 'Scanner le code QR';

  @override
  String get joinEvent => 'Rejoindre l\'événement';

  @override
  String get activeEvents => 'Événements actifs';

  @override
  String ongoingEvents(Object count) {
    return '$count en cours';
  }

  @override
  String get noActiveEvents => 'Aucun événement actif';

  @override
  String get joinEventToSeeHere => 'Rejoignez un événement pour le voir ici !';

  @override
  String get archivedEvents => 'Événements archivés';

  @override
  String get noArchivedEvents => 'Aucun événement archivé';

  @override
  String get archivedEventsEmpty => 'Vos événements archivés apparaîtront ici.';

  @override
  String get galleryTitle => 'Galerie';

  @override
  String get allPhotos => 'Toutes';

  @override
  String get soloPhotos => 'Solo';

  @override
  String get groupPhotos => 'Groupe';

  @override
  String get noPhotosYet => 'Pas encore de photos';

  @override
  String get yourEvents => 'Vos événements';

  @override
  String get scanEventQrCode => 'Scanner le code QR de l\'événement';

  @override
  String get camera => 'Caméra';

  @override
  String get galleryPicker => 'Galerie';

  @override
  String get previous => 'Précédent';

  @override
  String get retry => 'Réessayer';

  @override
  String get noEventsYet => 'Pas encore d’événements';

  @override
  String get pointCameraAtQrCode =>
      'Pointez votre caméra vers le code QR de l’événement';

  @override
  String get skipOptionalPhotos => 'Ignorer les photos facultatives';

  @override
  String get skip => 'Ignorer';

  @override
  String get completeEnrollment => 'Terminer l’enregistrement';

  @override
  String get uploadRequiredPhotosFirst =>
      'Importez d’abord les photos requises';

  @override
  String get nextStep => 'Étape suivante';

  @override
  String get complete => 'Terminer';

  @override
  String get uploadRequired => 'Importation requise';

  @override
  String get next => 'Suivant';

  @override
  String get securityAlert => 'Alerte de sécurité';

  @override
  String get noInternetConnection => 'Aucune connexion Internet';

  @override
  String get checkConnectionAndRetry =>
      'Veuillez vérifier votre connexion et réessayer.';

  @override
  String get previousStep => 'Étape précédente';

  @override
  String get preferences => 'PRÉFÉRENCES';

  @override
  String get appearance => 'Apparence';

  @override
  String get lightDarkMode => 'Mode clair / sombre';

  @override
  String get language => 'Langue';

  @override
  String get changeAppLanguage => 'Changer la langue de l\'application';

  @override
  String get selectTheme => 'Sélectionner le thème';

  @override
  String get selectLanguage => 'Sélectionner la langue';

  @override
  String get notifications => 'Notifications';

  @override
  String get manageAlertsAndActivity => 'Gérer les alertes et l\'activité';

  @override
  String get backupPhotos => 'Sauvegarder les photos';

  @override
  String get downloadPhotosAsZip =>
      'Télécharger toutes les photos en fichier ZIP';

  @override
  String get myAlbums => 'Mes albums';

  @override
  String get organizePhotosIntoAlbums => 'Organiser les photos en albums';

  @override
  String get mcMember => 'membre mc';

  @override
  String get changeProfilePhoto => 'Changer la photo de profil';

  @override
  String get photoUpdateFailed =>
      'Impossible de mettre à jour votre photo. Réessayez.';

  @override
  String get welcomeBack => 'Bon retour';

  @override
  String get authSubtitle => 'Vos souvenirs ne sont qu\'à un clic';

  @override
  String get emailLabel => 'E-mail';

  @override
  String get emailHint => 'nom@exemple.com';

  @override
  String get passwordLabel => 'Mot de passe';

  @override
  String get passwordHint => 'entrez votre mot de passe';

  @override
  String get logIn => 'Se connecter';

  @override
  String get dontHaveAccount => 'Vous n\'avez pas de compte ? ';

  @override
  String get signUp => 'S\'inscrire';

  @override
  String get joinTheAlbum => 'Rejoindre l\'album';

  @override
  String get fullNameLabel => 'Nom complet';

  @override
  String get fullNameHint => 'Entrez votre nom complet';

  @override
  String get fullNameRequired => 'Le nom complet est requis';

  @override
  String get confirmPasswordLabel => 'Confirmer le mot de passe';

  @override
  String get confirmPasswordHint => 'saisissez à nouveau le mot de passe';

  @override
  String get signUpAction => 'S\'inscrire';

  @override
  String get alreadyHaveAccount => 'Vous avez déjà un compte ? ';

  @override
  String get checkYourEmail => 'Vérifiez votre e-mail';

  @override
  String get otpSentSubtitle => 'Nous avons envoyé un code à 6 chiffres à ';

  @override
  String get verify => 'Vérifier';

  @override
  String get resendCode => 'Renvoyer le code';

  @override
  String resendCodeCountdown(int seconds) {
    return 'Renvoyer le code (${seconds}s)';
  }

  @override
  String get wrongEmail => 'Mauvais e-mail ? ';

  @override
  String get goBack => 'Retour';

  @override
  String get verifyYourEmail => 'Vérifiez votre e-mail';

  @override
  String get otpEnterCodeSubtitle =>
      'Veuillez entrer le code à 6 chiffres envoyé à votre e-mail';

  @override
  String get otpIncorrectCode => 'Code incorrect. Veuillez réessayer.';

  @override
  String get didntReceiveAnything => 'Vous n\'avez rien reçu ?';

  @override
  String get tryAgain => 'Réessayer';

  @override
  String get changeEmail => 'Changer d\'e-mail';

  @override
  String get resendCodeQuestion => 'Renvoyer le code ?';

  @override
  String get resendCodeModalPrefix =>
      'Nous allons envoyer un nouveau code de vérification à 6 chiffres à ';

  @override
  String get resendCodeModalSuffix =>
      '.\nVotre code précédent risque de ne plus fonctionner.';

  @override
  String get resendAction => 'Renvoyer';

  @override
  String get codeSentTitle => 'Code envoyé';

  @override
  String get codeSentBody =>
      'Un nouveau code de vérification a été envoyé à votre adresse e-mail.';

  @override
  String get continueAction => 'Continuer';

  @override
  String get couldntSendCodeTitle => 'Impossible d\'envoyer le code';

  @override
  String get couldntSendCodeBody =>
      'Nous n\'avons pas pu envoyer de nouveau code de vérification à votre adresse e-mail. Veuillez réessayer.';

  @override
  String get forgotPasswordTitle => 'Mot de passe oublié';

  @override
  String get forgotPasswordSubtitle =>
      'Entrez votre adresse e-mail pour recevoir un code de réinitialisation.';

  @override
  String get forgotPasswordEmailHelper =>
      'Nous enverrons un code de vérification à 6 chiffres à cet e-mail.';

  @override
  String get invalidEmailError => 'Veuillez entrer une adresse e-mail valide';

  @override
  String get sendCode => 'Envoyer le code';

  @override
  String get backToLogin => 'Retour à la connexion';

  @override
  String get createNewPasswordTitle => 'Créer un nouveau mot de passe';

  @override
  String get createNewPasswordSubtitle =>
      'Votre nouveau mot de passe doit être différent des précédents';

  @override
  String get newPasswordLabel => 'Nouveau mot de passe';

  @override
  String get passwordLengthHint =>
      'Le mot de passe doit contenir entre 8 et 16 caractères.';

  @override
  String get confirmShortHint => 'confirmer';

  @override
  String get passwordsDontMatch => 'Les mots de passe ne correspondent pas';

  @override
  String get resetPassword => 'Réinitialiser le mot de passe';

  @override
  String get forgotPasswordLink => 'Mot de passe oublié ?';

  @override
  String get rememberedIt => 'Vous vous en souvenez ?';

  @override
  String get passwordChangedTitle => 'Mot de passe modifié';

  @override
  String get passwordChangedSubtitle =>
      'Vous avez été déconnecté partout. Connectez-vous avec votre nouveau mot de passe.';

  @override
  String get changePasswordAction => 'Changer le mot de passe';

  @override
  String get enterNewPasswordHint => 'entrez un nouveau mot de passe';

  @override
  String resendCodeInSeconds(int seconds) {
    return 'Renvoyer dans ${seconds}s';
  }

  @override
  String get strengthWeak => 'Faible';

  @override
  String get strengthFair => 'Moyen';

  @override
  String get strengthGood => 'Bon';

  @override
  String get strengthStrong => 'Fort';
}
