import 'dart:io';
import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:flutter_svg/flutter_svg.dart';
import 'package:go_router/go_router.dart';
import 'package:image_picker/image_picker.dart';
import 'package:lucide_icons_flutter/lucide_icons.dart';

import '../../../../core/design/components.dart';
import '../../../../core/design/mascot.dart';
import '../../../../core/design/tokens.dart';
import '../../../../core/router/app_routes.dart';
import '../../../../di/injection_container.dart';
import '../../../member/data/member_api.dart';
import '../../domain/entities/face_photo_entity.dart';
import '../bloc/face_enrollment_bloc.dart';

/// Takes a selfie; swapped in tests.
typedef SelfieTaker = Future<String?> Function();

/// Figma ui / picture upload. "Ready to take a selfie?" with three tips, then
/// "Photo verification": Front / Left / Right tabs, one "Your picture" card
/// per angle (Open camera → Picture verified / not verified), and "Get
/// started" once all three are in. Each photo is checked on the server right
/// away (issue #148) so a bad one is retaken before sending.
/// With [retake], an enrolled member replaces their face from Profile and can
/// leave at any time; the current face stays until they finish.
class FaceEnrollmentScreen extends StatefulWidget {
  const FaceEnrollmentScreen({super.key, this.retake = false, this.takeSelfie, this.checkPhoto, this.startReady = false});

  final bool retake;
  final SelfieTaker? takeSelfie;

  /// Server check of one photo; null means "looks fine".
  final Future<String?> Function(String path)? checkPhoto;

  /// Skip the tips (golden tests of the second screen).
  final bool startReady;

  @override
  State<FaceEnrollmentScreen> createState() => _FaceEnrollmentScreenState();
}

const _angles = [FacePhotoType.frontal, FacePhotoType.leftProfile, FacePhotoType.rightProfile];
const _tabLabels = {
  FacePhotoType.frontal: 'Front profile',
  FacePhotoType.leftProfile: 'Left profile',
  FacePhotoType.rightProfile: 'Right profile',
};
const _hints = {
  FacePhotoType.frontal: 'Face the camera, good light, no sunglasses.',
  FacePhotoType.leftProfile: 'Turn your head a little to the left.',
  FacePhotoType.rightProfile: 'Turn your head a little to the right.',
};

class _FaceEnrollmentScreenState extends State<FaceEnrollmentScreen> {
  late bool _ready = widget.startReady;
  FacePhotoType _tab = FacePhotoType.frontal;
  final _checking = <FacePhotoType>{};
  final _serverErrors = <FacePhotoType, String>{};

  Future<String?> _defaultSelfie() async {
    final shot = await ImagePicker().pickImage(
      source: ImageSource.camera,
      preferredCameraDevice: CameraDevice.front,
      maxWidth: 2048,
      maxHeight: 2048,
      imageQuality: 95,
    );
    return shot?.path;
  }

  Future<String?> _defaultCheck(String path) async {
    try {
      final result = await sl<MemberApi>().checkFacePhoto(File(path));
      return result.ok ? null : result.message;
    } catch (_) {
      // The check is a convenience: if it can't run, the photos are still
      // checked when they're sent.
      return null;
    }
  }

  Future<void> _capture(FacePhotoType type) async {
    final path = await (widget.takeSelfie ?? _defaultSelfie)();
    if (path == null || !mounted) return;
    setState(() {
      _serverErrors.remove(type);
      _checking.add(type);
    });
    context.read<FaceEnrollmentBloc>().add(PhotoSelected(type: type, filePath: path));
    final problem = await (widget.checkPhoto ?? _defaultCheck)(path);
    if (!mounted) return;
    setState(() => _checking.remove(type));
    if (problem != null) {
      context.read<FaceEnrollmentBloc>().add(PhotoRemoved(type: type));
      setState(() => _serverErrors[type] = problem);
      return;
    }
    // Next angle after a short beat, like the web app.
    final i = _angles.indexOf(type);
    if (i < _angles.length - 1) {
      Future.delayed(const Duration(milliseconds: 600), () {
        if (mounted && _tab == type) setState(() => _tab = _angles[i + 1]);
      });
    }
  }

  void _clear(FacePhotoType type) {
    setState(() => _serverErrors.remove(type));
    context.read<FaceEnrollmentBloc>().add(PhotoRemoved(type: type));
  }

  void _privacy() {
    showMSheet<void>(
      context,
      title: 'Your face data',
      builder: (ctx) => Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          for (final (icon, text) in const [
            (LucideIcons.lock, 'Your photos are sent encrypted and turned into a face signature.'),
            (LucideIcons.shieldCheck, 'The signature is only used to find event photos you’re in.'),
            (LucideIcons.eyeOff, 'Other members never see your selfies.'),
            (LucideIcons.rotateCcw, 'You can retake your face any time from Profile.'),
          ])
            Padding(
              padding: const EdgeInsets.symmetric(vertical: 8),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Icon(icon, size: 18, color: ctx.m.primary),
                  const SizedBox(width: 12),
                  Expanded(child: Text(text, style: MText.sm)),
                ],
              ),
            ),
        ],
      ),
    );
  }

  void _close() => context.canPop() ? context.pop() : context.go(AppRoutes.account);

  @override
  Widget build(BuildContext context) {
    return BlocConsumer<FaceEnrollmentBloc, FaceEnrollmentState>(
      listenWhen: (a, b) => a.status != b.status,
      listener: (context, state) {
        if (state.isSuccess) {
          Future.delayed(const Duration(milliseconds: 2000), () {
            if (context.mounted) context.go(widget.retake ? AppRoutes.account : AppRoutes.home);
          });
        }
      },
      builder: (context, state) {
        if (state.isSuccess) return _Success(retake: widget.retake);
        if (!_ready) return _Tips(onReady: () => setState(() => _ready = true), onClose: widget.retake ? _close : null);
        return _Verification(
          state: state,
          tab: _tab,
          checking: _checking,
          serverErrors: _serverErrors,
          onTab: (t) => setState(() => _tab = t),
          onCapture: _capture,
          onClear: _clear,
          onSubmit: () => context.read<FaceEnrollmentBloc>().add(EnrollmentSubmitted(retake: widget.retake)),
          onPrivacy: _privacy,
          onClose: widget.retake ? _close : null,
        );
      },
    );
  }
}

/// "Ready to take a selfie?": the mascot with a bobbing "?", three tips.
class _Tips extends StatelessWidget {
  const _Tips({required this.onReady, this.onClose});

  final VoidCallback onReady;
  final VoidCallback? onClose;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    return Scaffold(
      backgroundColor: m.background,
      body: SafeArea(
        child: Stack(
          children: [
            Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 375),
                child: CustomScrollView(
                  slivers: [
                    SliverFillRemaining(
                      hasScrollBody: false,
                      child: Padding(
                        padding: const EdgeInsets.fromLTRB(24, 56, 24, 32),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            MRiseIn(child: Text('Ready to take a selfie?', textAlign: TextAlign.center, style: MText.hXsSemibold.copyWith(color: m.primary))),
                            const SizedBox(height: 56),
                            const MRiseIn(delay: Duration(milliseconds: 80), child: _QuestionMascot()),
                            const Spacer(),
                            const SizedBox(height: 48),
                            for (final (i, (asset, text)) in const [
                              ('face-mask', 'Remove anything that covers your face.'),
                              ('glasses', 'Take off your glasses to prevent glare or reflections.'),
                              ('light', 'Take your selfie in a well-lit space.'),
                            ].indexed) ...[
                              if (i > 0) const SizedBox(height: 15),
                              MRiseIn(delay: Duration(milliseconds: 160 + 80 * i), child: _Tip(asset: asset, text: text)),
                            ],
                            const SizedBox(height: 40),
                            MButton(label: 'I’m ready', onPressed: onReady),
                          ],
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),
            if (onClose != null) Positioned(right: 8, top: 8, child: _CloseButton(onTap: onClose!)),
          ],
        ),
      ),
    );
  }
}

class _QuestionMascot extends StatefulWidget {
  const _QuestionMascot();

  @override
  State<_QuestionMascot> createState() => _QuestionMascotState();
}

class _QuestionMascotState extends State<_QuestionMascot> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(vsync: this, duration: const Duration(milliseconds: 2400))..repeat();

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Center(
      child: SizedBox(
        width: 170,
        height: 173.5,
        child: Stack(
          clipBehavior: Clip.none,
          children: [
            const Mascot(height: 173.5, mood: MascotMood.up),
            Positioned(
              left: 85 + 76,
              top: -2,
              child: AnimatedBuilder(
                animation: _c,
                builder: (context, child) {
                  final t = math.sin(_c.value * 2 * math.pi);
                  return Transform.rotate(
                    angle: (5.85 + 6 * t) * math.pi / 180,
                    alignment: Alignment.bottomLeft,
                    child: Transform.translate(offset: Offset(0, -3 * t), child: child),
                  );
                },
                child: SvgPicture.asset('assets/figma/question.svg', width: 46.3, height: 52.5),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// A Figma tip row: a framed mini mascot wearing the accessory, a red ✕, then
/// the text.
class _Tip extends StatelessWidget {
  const _Tip({required this.asset, required this.text});

  final String asset;
  final String text;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    final (left, top, w, h, angle, opacity) = switch (asset) {
      'face-mask' => (0.8, 25.4, 51.1, 27.7, 0.0, 1.0),
      'glasses' => (-0.8, 20.0, 53.8, 16.4, 0.0, 1.0),
      _ => (-5.0, -3.0, 36.2, 51.3, 51.0, .8),
    };
    return Row(
      children: [
        SizedBox(
          width: 70,
          height: 77,
          child: Stack(
            clipBehavior: Clip.none,
            children: [
              Container(
                width: 70,
                height: 70,
                decoration: BoxDecoration(border: Border.all(color: m.ring, width: .5), borderRadius: BorderRadius.circular(4)),
                clipBehavior: Clip.antiAlias,
                child: Center(
                  child: SizedBox(
                    width: 52,
                    height: 53,
                    child: Stack(
                      clipBehavior: Clip.none,
                      children: [
                        const Mascot(height: 53, animate: false),
                        Positioned(
                          left: left,
                          top: top,
                          width: w,
                          height: h,
                          child: Opacity(
                            opacity: opacity,
                            child: Transform.rotate(angle: angle * math.pi / 180, child: SvgPicture.asset('assets/figma/$asset.svg', fit: BoxFit.fill)),
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
              ),
              Positioned(
                left: 27,
                top: 65,
                child: Container(
                  width: 16,
                  height: 16,
                  decoration: BoxDecoration(color: m.destructive, shape: BoxShape.circle),
                  child: const Icon(LucideIcons.x, size: 12, color: Colors.white),
                ),
              ),
            ],
          ),
        ),
        const SizedBox(width: 8),
        Expanded(child: Text(text, style: MText.lg)),
      ],
    );
  }
}

/// "Photo verification": the tabs, the picture card, Get started.
class _Verification extends StatelessWidget {
  const _Verification({
    required this.state,
    required this.tab,
    required this.checking,
    required this.serverErrors,
    required this.onTab,
    required this.onCapture,
    required this.onClear,
    required this.onSubmit,
    required this.onPrivacy,
    this.onClose,
  });

  final FaceEnrollmentState state;
  final FacePhotoType tab;
  final Set<FacePhotoType> checking;
  final Map<FacePhotoType, String> serverErrors;
  final ValueChanged<FacePhotoType> onTab;
  final ValueChanged<FacePhotoType> onCapture;
  final ValueChanged<FacePhotoType> onClear;
  final VoidCallback onSubmit;
  final VoidCallback onPrivacy;
  final VoidCallback? onClose;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    bool done(FacePhotoType t) => state.photos.containsKey(t) && !checking.contains(t);
    final allDone = _angles.every(done);
    final error = serverErrors[tab] ?? state.photoErrors[tab];
    return Stack(
      children: [
        Scaffold(
          backgroundColor: m.background,
          body: SafeArea(
            child: Stack(
              children: [
                Center(
                  child: ConstrainedBox(
                    constraints: const BoxConstraints(maxWidth: 440),
                    child: CustomScrollView(
                      slivers: [
                        SliverFillRemaining(
                          hasScrollBody: false,
                          child: Padding(
                            padding: const EdgeInsets.fromLTRB(24, 56, 24, 32),
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.stretch,
                              children: [
                                Text('Photo verification', style: MText.hSmSemibold.copyWith(color: m.primary)),
                                const SizedBox(height: 8),
                                Text(
                                  'We need your picture, so we can use it to find the event pictures you appear in.',
                                  style: MText.sm.copyWith(color: m.mutedForeground),
                                ),
                                const SizedBox(height: 40),
                                MTabs<FacePhotoType>(
                                  value: tab,
                                  onChanged: onTab,
                                  options: [for (final t in _angles) (t, '${done(t) ? '✓ ' : ''}${_tabLabels[t]}')],
                                ),
                                const SizedBox(height: 32),
                                AnimatedSwitcher(
                                  duration: const Duration(milliseconds: 250),
                                  transitionBuilder: (c, a) => FadeTransition(
                                    opacity: a,
                                    child: SlideTransition(position: Tween(begin: const Offset(.04, 0), end: Offset.zero).animate(a), child: c),
                                  ),
                                  child: Container(
                                    key: ValueKey(tab),
                                    padding: const EdgeInsets.all(16),
                                    decoration: BoxDecoration(
                                      color: m.card,
                                      borderRadius: BorderRadius.circular(MRadius.lg),
                                      border: Border.all(color: m.border),
                                      boxShadow: MShadows.xs,
                                    ),
                                    child: Column(
                                      crossAxisAlignment: CrossAxisAlignment.stretch,
                                      children: [
                                        Text('Your picture', style: MText.lgMedium),
                                        const SizedBox(height: 4),
                                        Text(_hints[tab]!, style: MText.xs.copyWith(color: m.mutedForeground)),
                                        const SizedBox(height: 24),
                                        _PictureSlot(
                                          path: state.photos[tab],
                                          checking: checking.contains(tab) || state.loadingPhotoTypes.contains(tab),
                                          error: error,
                                          onCapture: () => onCapture(tab),
                                          onClear: () => onClear(tab),
                                        ),
                                      ],
                                    ),
                                  ),
                                ),
                                if (state.submitError != null) ...[const SizedBox(height: 16), MErrorAlert(message: state.submitError!)],
                                const Spacer(),
                                const SizedBox(height: 40),
                                MButton(label: 'Get started', loading: state.isSubmitting, onPressed: allDone && state.canSubmit ? onSubmit : null),
                                const SizedBox(height: 12),
                                Center(
                                  child: TextButton.icon(
                                    onPressed: onPrivacy,
                                    icon: Icon(LucideIcons.lock, size: 12, color: m.mutedForeground),
                                    label: Text('Encrypted & protected', style: MText.xs.copyWith(fontWeight: FontWeight.w500, color: m.mutedForeground)),
                                  ),
                                ),
                              ],
                            ),
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
                if (onClose != null) Positioned(right: 8, top: 8, child: _CloseButton(onTap: onClose!)),
              ],
            ),
          ),
        ),
        if (state.isSubmitting) const _Uploading(),
      ],
    );
  }
}

/// The dashed Figma zone: "Open camera", then "Picture verified" (Retake) or
/// "Picture not verified" (Try again).
class _PictureSlot extends StatelessWidget {
  const _PictureSlot({required this.path, required this.checking, required this.error, required this.onCapture, required this.onClear});

  final String? path;
  final bool checking;
  final String? error;
  final VoidCallback onCapture;
  final VoidCallback onClear;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    Widget badge(IconData icon, Color c) => TweenAnimationBuilder<double>(
      tween: Tween(begin: .6, end: 1),
      duration: const Duration(milliseconds: 300),
      curve: const Cubic(0.16, 1, 0.3, 1),
      builder: (context, s, child) => Transform.scale(scale: s, child: child),
      child: Container(
        width: 36,
        height: 36,
        decoration: BoxDecoration(
          color: c.withValues(alpha: .1),
          borderRadius: BorderRadius.circular(MRadius.md),
          border: Border.all(color: c.withValues(alpha: .2)),
        ),
        child: Icon(icon, size: 20, color: c),
      ),
    );
    final Widget content;
    if (checking) {
      content = Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          SizedBox.square(dimension: 28, child: CircularProgressIndicator(strokeWidth: 2.5, color: m.primary)),
          const SizedBox(height: 12),
          Text('Checking your picture…', style: MText.smMedium.copyWith(color: m.primary)),
        ],
      );
    } else if (error != null) {
      content = Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          badge(LucideIcons.circleX, m.destructive),
          const SizedBox(height: 12),
          Text('Picture not verified', style: MText.smMedium.copyWith(color: m.destructive)),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 24),
            child: Text(error!, textAlign: TextAlign.center, style: MText.xs.copyWith(color: m.mutedForeground)),
          ),
          const SizedBox(height: 12),
          MButton(label: 'Try again', size: MButtonSize.sm, variant: MButtonVariant.secondary, onPressed: () {
            onClear();
            onCapture();
          }),
        ],
      );
    } else if (path != null) {
      content = Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          badge(LucideIcons.circleCheck, m.success),
          const SizedBox(height: 12),
          Text('Picture verified', style: MText.smMedium.copyWith(color: m.success)),
          Text(path!.split('/').last, maxLines: 1, overflow: TextOverflow.ellipsis, style: MText.xs.copyWith(color: m.mutedForeground)),
          const SizedBox(height: 12),
          MButton(label: 'Retake', icon: LucideIcons.rotateCcw, size: MButtonSize.sm, variant: MButtonVariant.secondary, onPressed: onCapture),
        ],
      );
    } else {
      content = MButton(label: 'Open camera', icon: LucideIcons.camera, size: MButtonSize.sm, onPressed: onCapture);
    }
    return AspectRatio(
      aspectRatio: 219 / 178,
      child: CustomPaint(
        foregroundPainter: _DashedBorder(color: m.ring, radius: MRadius.md),
        child: ClipRRect(
          borderRadius: BorderRadius.circular(MRadius.md),
          child: Stack(
            fit: StackFit.expand,
            children: [
              ColoredBox(color: m.muted),
              if (path != null && !checking && error == null) Opacity(opacity: .15, child: Image.file(File(path!), fit: BoxFit.cover)),
              Center(child: AnimatedSwitcher(duration: const Duration(milliseconds: 200), child: KeyedSubtree(key: ValueKey('$checking$error$path'), child: content))),
            ],
          ),
        ),
      ),
    );
  }
}

class _DashedBorder extends CustomPainter {
  _DashedBorder({required this.color, required this.radius});

  final Color color;
  final double radius;

  @override
  void paint(Canvas canvas, Size size) {
    final path = Path()..addRRect(RRect.fromRectAndRadius((Offset.zero & size).deflate(.5), Radius.circular(radius)));
    final paint = Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1;
    for (final metric in path.computeMetrics()) {
      for (var d = 0.0; d < metric.length; d += 8) {
        canvas.drawPath(metric.extractPath(d, math.min(d + 4, metric.length)), paint);
      }
    }
  }

  @override
  bool shouldRepaint(covariant _DashedBorder old) => old.color != color;
}

class _CloseButton extends StatelessWidget {
  const _CloseButton({required this.onTap});

  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return IconButton(
      tooltip: 'Cancel and keep your current face',
      onPressed: onTap,
      icon: Icon(LucideIcons.x, size: 20, color: context.m.mutedForeground),
    );
  }
}

/// Sending the photos: a veil with the mascot looking down and a progress line.
class _Uploading extends StatelessWidget {
  const _Uploading();

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    return Positioned.fill(
      child: ColoredBox(
        color: m.background.withValues(alpha: .92),
        child: Center(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const Mascot(height: 100, mood: MascotMood.down),
              const SizedBox(height: 24),
              Text('Setting up your face…', style: MText.lgSemibold.copyWith(color: m.primary)),
              const SizedBox(height: 4),
              Text('This takes a few seconds.', style: MText.sm.copyWith(color: m.mutedForeground)),
              const SizedBox(height: 20),
              SizedBox(width: 160, child: LinearProgressIndicator(minHeight: 4, borderRadius: BorderRadius.circular(2))),
            ],
          ),
        ),
      ),
    );
  }
}

/// Done: the mascot with the excited marks, then off to the app.
class _Success extends StatelessWidget {
  const _Success({required this.retake});

  final bool retake;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    return Scaffold(
      backgroundColor: m.background,
      body: Center(
        child: MRiseIn(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              SizedBox(
                width: 170,
                height: 160,
                child: Stack(
                  clipBehavior: Clip.none,
                  children: [
                    const Center(child: Mascot(height: 150)),
                    Positioned(right: -6, top: -6, child: SvgPicture.asset('assets/figma/mark-1.svg', width: 16.9, height: 25.4)),
                    Positioned(right: -22, top: 10, child: Transform.rotate(angle: .62, child: SvgPicture.asset('assets/figma/mark-2.svg', width: 17.7, height: 25.4))),
                  ],
                ),
              ),
              const SizedBox(height: 28),
              Text(retake ? 'Face updated' : 'You’re all set!', style: MText.hXsSemibold.copyWith(color: m.primary)),
              const SizedBox(height: 8),
              Padding(
                padding: const EdgeInsets.symmetric(horizontal: 40),
                child: Text(
                  retake ? 'We’re looking for your photos again.' : 'We’ll find the event photos you appear in.',
                  textAlign: TextAlign.center,
                  style: MText.md.copyWith(color: m.mutedForeground),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
