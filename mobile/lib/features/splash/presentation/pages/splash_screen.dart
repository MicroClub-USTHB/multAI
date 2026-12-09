import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:go_router/go_router.dart';
import 'package:lucide_icons_flutter/lucide_icons.dart';

import '../../../../core/design/components.dart';
import '../../../../core/design/mascot.dart';
import '../../../../core/design/tokens.dart';
import '../../../../di/injection_container.dart';
import '../bloc/splash_bloc.dart';

/// Cold start: the Figma mascot hops over its shadow on the lavender gradient
/// while the session loads. Offline and security problems get their own
/// screens.
class SplashScreen extends StatelessWidget {
  const SplashScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return BlocProvider(
      create: (_) => sl<SplashBloc>()..add(const InitializeApp()),
      child: BlocConsumer<SplashBloc, SplashState>(
        listener: (context, state) {
          if (state is SplashError) showMToast(context, state.message, error: true);
          if (state is SplashLoaded) context.go(state.route);
        },
        builder: (context, state) {
          if (state is SplashOffline) {
            return _Problem(
              icon: LucideIcons.wifiOff,
              kicker: 'You’re offline',
              title: 'Can’t reach MultiAI',
              text: 'Check your connection, then try again.',
              action: MButton(
                label: 'Try again',
                icon: LucideIcons.refreshCw,
                size: MButtonSize.md,
                expand: false,
                onPressed: () => context.read<SplashBloc>().add(const RetryConnection()),
              ),
            );
          }
          if (state is SplashSecurityWarning) {
            return _Problem(icon: LucideIcons.shieldAlert, kicker: 'Security alert', title: 'This device isn’t safe', text: state.message);
          }
          return const SplashView();
        },
      ),
    );
  }
}

/// The loading look on its own (golden tests render it).
class SplashView extends StatefulWidget {
  const SplashView({super.key});

  @override
  State<SplashView> createState() => _SplashViewState();
}

class _SplashViewState extends State<SplashView> with SingleTickerProviderStateMixin {
  late final AnimationController _hop = AnimationController(vsync: this, duration: const Duration(milliseconds: 1500))..repeat();

  @override
  void dispose() {
    _hop.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    return Scaffold(
      body: DecoratedBox(
        decoration: BoxDecoration(
          gradient: LinearGradient(begin: Alignment.topCenter, end: Alignment.bottomCenter, colors: [m.secondary, m.background]),
        ),
        child: Center(
          child: Semantics(
            label: 'Loading MultiAI',
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                AnimatedBuilder(
                  animation: _hop,
                  builder: (context, _) {
                    final t = _hop.value;
                    // Up and down with a squash on landing (cubic-bezier(.33,0,.4,1)).
                    final h = math.sin(t * math.pi);
                    final squash = t < .08 || t > .92 ? .92 : 1.0;
                    return Column(
                      children: [
                        Transform.translate(
                          offset: Offset(0, -28 * h),
                          child: Transform(
                            alignment: Alignment.bottomCenter,
                            transform: Matrix4.diagonal3Values(2 - squash, squash, 1),
                            child: const Mascot(height: 144, animate: false),
                          ),
                        ),
                        const SizedBox(height: 10),
                        Container(
                          width: 96 * (1 - .35 * h),
                          height: 14,
                          decoration: BoxDecoration(
                            color: MColors.primary.withValues(alpha: .12 * (1 - .5 * h)),
                            borderRadius: BorderRadius.circular(7),
                          ),
                        ),
                      ],
                    );
                  },
                ),
                const SizedBox(height: 32),
                MRiseIn(child: Text('MultiAi', style: MText.hXsSemibold.copyWith(color: m.primary))),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _Problem extends StatelessWidget {
  const _Problem({required this.icon, required this.kicker, required this.title, required this.text, this.action});

  final IconData icon;
  final String kicker;
  final String title;
  final String text;
  final Widget? action;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: MRiseIn(
            child: Padding(
              padding: const EdgeInsets.all(24),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  const Mascot(height: 96, mood: MascotMood.sad),
                  const SizedBox(height: 24),
                  Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(icon, size: 16, color: m.mutedForeground),
                      const SizedBox(width: 8),
                      Text(kicker, style: MText.smMedium.copyWith(color: m.mutedForeground)),
                    ],
                  ),
                  const SizedBox(height: 12),
                  Text(title, textAlign: TextAlign.center, style: MText.hSmSemibold.copyWith(color: m.primary)),
                  const SizedBox(height: 8),
                  ConstrainedBox(
                    constraints: const BoxConstraints(maxWidth: 320),
                    child: Text(text, textAlign: TextAlign.center, style: MText.md.copyWith(color: m.mutedForeground)),
                  ),
                  if (action != null) ...[const SizedBox(height: 32), action!],
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
