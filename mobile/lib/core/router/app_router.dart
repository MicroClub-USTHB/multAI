import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:go_router/go_router.dart';
import 'package:multai_mobile/features/onboarding/presentation/screens/onboarding_screen.dart';
import 'package:multai_mobile/features/splash/presentation/pages/splash_screen.dart';

import '../../di/injection_container.dart' as di;
import '../../features/account/presentation/screens/account_screen.dart';
import '../../features/auth/presentation/screens/forgot_password_page.dart';
import '../../features/auth/presentation/screens/login/login_page.dart';
import '../../features/auth/presentation/screens/register/register_page.dart';
import '../../features/events/domain/entities/event_entity.dart';
import '../../features/events/presentation/screens/event_detail_screen.dart';
import '../../features/events/presentation/screens/events_screen.dart';
import '../../features/face_enrollment/presentation/bloc/face_enrollment_bloc.dart';
import '../../features/face_enrollment/presentation/screens/face_enrollment_screen.dart';
import '../../features/gallery/presentation/screens/gallery_screen.dart';
import '../../features/home/presentation/screens/home_screen.dart';
import '../../features/home/presentation/screens/home_shell.dart';
import '../../features/member/data/member_models.dart';
import '../../features/member/presentation/collections_screens.dart';
import '../../features/member/presentation/uploads_screen.dart';
import '../../features/notifications/presentation/screens/notifications_screen.dart';
import '../../features/photo_approval/presentation/bloc/photo_approval_bloc.dart';
import '../../features/photo_approval/presentation/screens/photo_approval_page.dart';
import 'app_routes.dart';

/// Tabs swap with a quick fade; pushed pages slide in from the right.
Page<void> _fade(GoRouterState state, Widget child) => CustomTransitionPage<void>(
  key: state.pageKey,
  child: child,
  transitionDuration: const Duration(milliseconds: 220),
  transitionsBuilder: (context, a, _, child) => FadeTransition(opacity: CurvedAnimation(parent: a, curve: Curves.easeOut), child: child),
);

final GoRouter appRouter = GoRouter(
  initialLocation: AppRoutes.splash,
  routes: [
    GoRoute(path: AppRoutes.splash, builder: (context, state) => const SplashScreen()),
    GoRoute(path: AppRoutes.onboarding, builder: (context, state) => const OnboardingScreen()),

    // ── Auth ──────────────────────────────────────────────────────────────
    GoRoute(path: AppRoutes.login, pageBuilder: (context, state) => _fade(state, const LoginPage())),
    GoRoute(path: AppRoutes.register, pageBuilder: (context, state) => _fade(state, const RegisterPage())),
    GoRoute(
      path: AppRoutes.forgotPassword,
      builder: (context, state) => ForgotPasswordPage(email: state.extra is String ? state.extra as String : null),
    ),

    // ── Face enrollment (also "Retake your face" with ?retake=1) ──────────
    GoRoute(
      path: AppRoutes.faceEnrollment,
      builder: (context, state) => BlocProvider(
        create: (_) => di.sl<FaceEnrollmentBloc>(),
        child: FaceEnrollmentScreen(retake: state.uri.queryParameters['retake'] == '1'),
      ),
    ),

    // ── Photo approvals ───────────────────────────────────────────────────
    GoRoute(
      path: AppRoutes.photoApproval,
      builder: (context, state) => BlocProvider(
        create: (_) => di.sl<PhotoApprovalBloc>(),
        child: PhotoApprovalPage(focusPhotoId: state.uri.queryParameters['photoId']),
      ),
    ),

    // ── Signed in: the floating tab bar ───────────────────────────────────
    ShellRoute(
      builder: (context, state, child) => HomeShell(child: child),
      routes: [
        GoRoute(path: AppRoutes.home, pageBuilder: (context, state) => _fade(state, const HomeScreen())),
        GoRoute(
          path: AppRoutes.events,
          pageBuilder: (context, state) => _fade(state, const EventsScreen()),
          routes: [
            GoRoute(
              path: AppRoutes.eventDetailPath,
              builder: (context, state) => EventDetailScreen(
                eventId: state.pathParameters['id']!,
                event: state.extra is EventEntity ? state.extra as EventEntity : null,
              ),
            ),
          ],
        ),
        GoRoute(path: AppRoutes.gallery, pageBuilder: (context, state) => _fade(state, const GalleryScreen())),
        GoRoute(path: AppRoutes.account, pageBuilder: (context, state) => _fade(state, const AccountScreen())),
        GoRoute(path: AppRoutes.notifications, builder: (context, state) => const NotificationsScreen()),
        GoRoute(path: AppRoutes.favorites, builder: (context, state) => const FavoritesScreen()),
        GoRoute(path: AppRoutes.albums, builder: (context, state) => const AlbumsScreen()),
        GoRoute(
          path: AppRoutes.albumDetail,
          redirect: (context, state) => state.extra is MemberAlbum ? null : AppRoutes.albums,
          builder: (context, state) => AlbumScreen(album: state.extra! as MemberAlbum),
        ),
        GoRoute(path: AppRoutes.uploads, builder: (context, state) => const UploadsScreen()),
      ],
    ),
  ],
);
