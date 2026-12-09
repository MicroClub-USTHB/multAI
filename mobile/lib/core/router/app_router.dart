import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:go_router/go_router.dart';
import 'package:multai_mobile/features/onboarding/presentation/screens/onboarding_screen.dart';
import 'package:multai_mobile/features/splash/presentation/pages/splash_screen.dart';
import '../../features/events/presentation/screens/event_grid_screen.dart';

import '../../di/injection_container.dart' as di;
import '../../features/auth/presentation/screens/forgot_password/create_new_password_screen.dart';
import '../../features/auth/presentation/screens/forgot_password/forgot_password_screen.dart';
import '../../features/auth/presentation/screens/login/login_page.dart';
import '../../features/auth/presentation/screens/register/register_page.dart';
import '../../features/face_enrollment/presentation/screens/face_enrollment_screen.dart';
import '../../features/face_enrollment/presentation/bloc/face_enrollment_bloc.dart';
import '../../features/home/presentation/screens/home_shell.dart';
import '../../features/events/presentation/screens/events_screen.dart';
import '../../features/gallery/presentation/screens/gallery_screen.dart';
import '../../features/account/presentation/screens/account_screen.dart';
import '../../features/notifications/presentation/screens/notifications_screen.dart';
import '../../features/photo_approval/presentation/bloc/photo_approval_bloc.dart';
import '../../features/photo_approval/presentation/screens/photo_approval_page.dart';
import '../../features/backup/presentation/screens/backup_screen.dart';
import '../../features/albums/presentation/screens/albums_screen.dart';
import '../../features/albums/presentation/screens/album_detail_screen.dart';
import 'app_routes.dart';

final GoRouter appRouter = GoRouter(
  initialLocation: AppRoutes.splash,
  routes: [
    // ── Splash Screen (initial route) ───────────────────────────────────────
    GoRoute(
      path: AppRoutes.splash,
      builder: (context, state) => const SplashScreen(),
    ),
    // ── Onboarding ───────────────────────────────────────────────────────────
    GoRoute(
      path: AppRoutes.onboarding,
      builder: (context, state) => const OnboardingScreen(),
    ),

    // ── Auth ──────────────────────────────────────────────────────────────────
    GoRoute(
      path: AppRoutes.login,
      builder: (context, state) => const LoginPage(),
    ),
    GoRoute(
      path: AppRoutes.register,
      builder: (context, state) => const RegisterPage(),
    ),
    GoRoute(
      path: AppRoutes.forgotPassword,
      builder: (context, state) => const ForgotPasswordScreen(),
    ),
    GoRoute(
      path: AppRoutes.resetPassword,
      builder: (context, state) => const CreateNewPasswordScreen(),
    ),

    // ── Face Enrollment ────────────────────────────────────────────────────────
    GoRoute(
      path: AppRoutes.faceEnrollment,
      builder: (context, state) => BlocProvider(
        create: (_) => di.sl<FaceEnrollmentBloc>(),
        child: const FaceEnrollmentScreen(),
      ),
    ),

    // ── Photo Approval ────────────────────────────────────────────────────────
    GoRoute(
      path: AppRoutes.photoApproval,
      builder: (context, state) => BlocProvider(
        create: (_) => di.sl<PhotoApprovalBloc>(),
        child: const PhotoApprovalPage(),
      ),
    ),

    // ── Backup ────────────────────────────────────────────────────────────────
    GoRoute(
      path: AppRoutes.backup,
      builder: (context, state) => const BackupScreen(),
    ),

    // ── Albums ────────────────────────────────────────────────────────────────
    GoRoute(
      path: AppRoutes.albums,
      builder: (context, state) => const AlbumsScreen(),
    ),

    GoRoute(
      path: AppRoutes.albumDetail,
      builder: (context, state) {
        final albumName = state.uri.queryParameters['name'] ?? '';
        return AlbumDetailScreen(albumName: albumName);
      },
    ),

    // ── Home shell with bottom nav ─────────────────────────────────────────────
    ShellRoute(
      builder: (context, state, child) => HomeShell(child: child),
      routes: [
        GoRoute(
          path: AppRoutes.events,
          builder: (context, state) => const EventsScreen(),
        ),
        GoRoute(
          path: AppRoutes.eventGrid,
          builder: (context, state) => const EventGridScreen(),
        ),
        GoRoute(
          path: AppRoutes.gallery,
          builder: (context, state) => GalleryScreen(),
        ),
        GoRoute(
          path: AppRoutes.account,
          builder: (context, state) => const AccountScreen(),
        ),
        GoRoute(
          path: AppRoutes.notifications,
          builder: (context, state) => const NotificationsScreen(),
        ),
      ],
    ),
  ],
);
