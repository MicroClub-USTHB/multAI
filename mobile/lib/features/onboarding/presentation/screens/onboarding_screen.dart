import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:go_router/go_router.dart';
import 'package:lucide_icons_flutter/lucide_icons.dart';

import '../../../../core/design/components.dart';
import '../../../../core/design/mascot.dart';
import '../../../../core/design/tokens.dart';
import '../../../../di/injection_container.dart';
import '../bloc/onboarding_bloc.dart';

const _slides = [
  ('Photos find\ntheir people.', 'Micro Club’s team covers every event. MultiAI finds you in every shot.'),
  ('One selfie,\nevery photo.', 'Enroll your face once. We match it across every event you join.'),
  ('Yours to\nkeep.', 'Approve, download and share your photos whenever you want.'),
];

/// First launch: primary page, the mascot looking around as the slides
/// change, a big tight headline, dots and a white button.
class OnboardingScreen extends StatelessWidget {
  const OnboardingScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return BlocProvider(
      create: (_) => sl<OnboardingBloc>(),
      child: BlocListener<OnboardingBloc, OnboardingState>(
        listener: (context, state) {
          if (state is OnboardingComplete) context.go(state.route);
        },
        child: Builder(builder: (ctx) => OnboardingView(onDone: () => ctx.read<OnboardingBloc>().add(CompleteOnboarding()))),
      ),
    );
  }
}

class OnboardingView extends StatefulWidget {
  const OnboardingView({super.key, required this.onDone});

  final VoidCallback onDone;

  @override
  State<OnboardingView> createState() => _OnboardingViewState();
}

class _OnboardingViewState extends State<OnboardingView> {
  final _pager = PageController();
  int _page = 0;

  @override
  void dispose() {
    _pager.dispose();
    super.dispose();
  }

  bool get _last => _page == _slides.length - 1;

  void _next() {
    if (_last) {
      widget.onDone();
    } else {
      _pager.nextPage(duration: const Duration(milliseconds: 420), curve: Curves.easeOutCubic);
    }
  }

  @override
  Widget build(BuildContext context) {
    const white = Colors.white;
    final height = MediaQuery.sizeOf(context).height;
    return Scaffold(
      backgroundColor: MColors.primary,
      body: Stack(
        children: [
          // Soft glows (blurred discs) in the corners.
          Positioned(top: -128, right: -128, child: _Glow(color: white.withValues(alpha: .10))),
          Positioned(bottom: -160, left: -128, child: _Glow(color: MColors.foreground.withValues(alpha: .40))),
          SafeArea(
            child: Column(
              children: [
                Padding(
                  padding: const EdgeInsets.fromLTRB(24, 16, 24, 0),
                  child: Row(
                    children: [
                      const Mascot(height: 32, animate: false),
                      const SizedBox(width: 8),
                      Text('MultiAi', style: MText.xlSemibold.copyWith(color: white)),
                      const Spacer(),
                      AnimatedOpacity(
                        opacity: _last ? 0 : 1,
                        duration: const Duration(milliseconds: 200),
                        child: OutlinedButton(
                          onPressed: _last ? null : widget.onDone,
                          style: OutlinedButton.styleFrom(
                            minimumSize: const Size(0, 28),
                            padding: const EdgeInsets.symmetric(horizontal: 12),
                            side: BorderSide(color: white.withValues(alpha: .25)),
                            shape: const StadiumBorder(),
                            foregroundColor: white.withValues(alpha: .8),
                          ),
                          child: Text('Skip', style: MText.xs.copyWith(fontWeight: FontWeight.w500, color: white.withValues(alpha: .8))),
                        ),
                      ),
                    ],
                  ),
                ),
                SizedBox(height: height * .06),
                DecoratedBox(
                  decoration: const BoxDecoration(
                    boxShadow: [BoxShadow(color: Color(0x73000350), blurRadius: 40, offset: Offset(0, 30))],
                    shape: BoxShape.circle,
                  ),
                  child: Mascot(height: (height * .22).clamp(100, 176), mood: [MascotMood.idle, MascotMood.down, MascotMood.up][_page]),
                ),
                Expanded(
                  child: PageView.builder(
                    controller: _pager,
                    itemCount: _slides.length,
                    onPageChanged: (i) => setState(() => _page = i),
                    itemBuilder: (context, i) {
                      final (title, text) = _slides[i];
                      return Padding(
                        padding: const EdgeInsets.fromLTRB(24, 0, 24, 40),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          mainAxisAlignment: MainAxisAlignment.end,
                          children: [
                            Text(title, style: MText.jakarta(52, 53, FontWeight.w600).copyWith(color: white, letterSpacing: -1.8)),
                            const SizedBox(height: 20),
                            ConstrainedBox(
                              constraints: const BoxConstraints(maxWidth: 384),
                              child: Text(text, style: MText.md.copyWith(color: white.withValues(alpha: .75), height: 1.6)),
                            ),
                          ],
                        ),
                      );
                    },
                  ),
                ),
                Padding(
                  padding: const EdgeInsets.fromLTRB(24, 0, 24, 24),
                  child: Column(
                    children: [
                      Semantics(
                        label: 'Slide ${_page + 1} of ${_slides.length}',
                        child: Row(
                          children: [
                            for (var i = 0; i < _slides.length; i++)
                              AnimatedContainer(
                                duration: const Duration(milliseconds: 300),
                                margin: const EdgeInsets.only(right: 6),
                                width: i == _page ? 24 : 6,
                                height: 4,
                                decoration: BoxDecoration(
                                  color: i == _page ? white : white.withValues(alpha: .35),
                                  borderRadius: BorderRadius.circular(2),
                                ),
                              ),
                          ],
                        ),
                      ),
                      const SizedBox(height: 24),
                      MButton(
                        label: _last ? 'Get started' : 'Next',
                        variant: MButtonVariant.inverted,
                        trailingIcon: _last ? LucideIcons.check : LucideIcons.arrowRight,
                        onPressed: _next,
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _Glow extends StatelessWidget {
  const _Glow({required this.color});

  final Color color;

  @override
  Widget build(BuildContext context) {
    return IgnorePointer(
      child: Container(
        width: 420,
        height: 420,
        decoration: BoxDecoration(shape: BoxShape.circle, color: color, boxShadow: [BoxShadow(color: color, blurRadius: 80, spreadRadius: 20)]),
      ),
    );
  }
}
