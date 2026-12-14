import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter_svg/flutter_svg.dart';
import 'package:path_drawing/path_drawing.dart';

/// Where the mascot looks (Figma ui / Animations).
enum MascotMood { idle, down, up, sad }

/// The MultiAI blob from Figma (Login, node 36:6350), drawn at any size.
/// Body and glow are painted (hard-light, blur 34 as in Figma) so they stay
/// sharp; eyes and pupils are the Figma SVGs. Floats, blinks, and moves its
/// eyes with [mood].
class Mascot extends StatefulWidget {
  const Mascot({super.key, this.height = 138, this.mood = MascotMood.idle, this.animate = true});

  final double height;
  final MascotMood mood;
  final bool animate;

  /// Figma frame of the mascot.
  static const Size frame = Size(135.198, 138);

  @override
  State<Mascot> createState() => _MascotState();
}

class _MascotState extends State<Mascot> with TickerProviderStateMixin {
  late final AnimationController _float = AnimationController(vsync: this, duration: const Duration(milliseconds: 4500));
  late final AnimationController _blink = AnimationController(vsync: this, duration: const Duration(milliseconds: 5000));

  @override
  void initState() {
    super.initState();
    if (widget.animate) {
      _float.repeat();
      _blink.repeat();
    }
  }

  @override
  void dispose() {
    _float.dispose();
    _blink.dispose();
    super.dispose();
  }

  Offset get _pupilShift => switch (widget.mood) {
    MascotMood.idle => Offset.zero,
    MascotMood.down => const Offset(0, 5),
    MascotMood.sad => const Offset(0, 3),
    MascotMood.up => const Offset(0, -15),
  };

  @override
  Widget build(BuildContext context) {
    final reduce = MediaQuery.maybeDisableAnimationsOf(context) ?? false;
    return SizedBox(
      height: widget.height,
      width: widget.height * Mascot.frame.width / Mascot.frame.height,
      child: FittedBox(
        child: AnimatedBuilder(
          animation: Listenable.merge([_float, _blink]),
          builder: (context, _) {
            final t = reduce ? 0.0 : _float.value;
            final lift = -6 * (0.5 - 0.5 * math.cos(2 * math.pi * t));
            final tilt = -2 * (0.5 - 0.5 * math.cos(2 * math.pi * t)) * math.pi / 180;
            // Blink: closed between 92% and 98% of the cycle.
            final b = reduce ? 0.0 : _blink.value;
            final eyeScale = (b > 0.92 && b < 0.98) ? 1 - 0.9 * math.sin((b - 0.92) / 0.06 * math.pi) : 1.0;
            return Transform.translate(
              offset: Offset(0, lift),
              child: Transform.rotate(
                angle: tilt,
                child: SizedBox.fromSize(
                  size: Mascot.frame,
                  child: Stack(
                    clipBehavior: Clip.none,
                    children: [
                      const Positioned.fill(child: CustomPaint(painter: MascotBodyPainter())),
                      Positioned(
                        left: 40.41,
                        top: 48.05,
                        width: 57.878,
                        height: 39.313,
                        child: Transform.scale(
                          scaleY: eyeScale,
                          child: Stack(
                            clipBehavior: Clip.hardEdge,
                            children: [
                              SvgPicture.asset('assets/figma/eyes.svg', width: 57.878, height: 39.313),
                              AnimatedPositioned(
                                duration: const Duration(milliseconds: 300),
                                curve: Curves.easeOut,
                                left: 0,
                                right: 0,
                                top: widget.mood == MascotMood.sad ? 0 : -24,
                                height: 24,
                                child: const ClipPath(clipper: _EyesClipper(), child: CustomPaint(painter: _LidsPainter())),
                              ),
                              AnimatedPositioned(
                                duration: const Duration(milliseconds: 300),
                                curve: const Cubic(0.2, 0.8, 0.2, 1),
                                left: 55.69 - 40.41 + _pupilShift.dx,
                                top: 69.71 - 48.05 + _pupilShift.dy,
                                width: 27.302,
                                height: 10.181,
                                child: SvgPicture.asset('assets/figma/pupils.svg'),
                              ),
                            ],
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            );
          },
        ),
      ),
    );
  }
}

/// Figma "Ellipse 37" (#D9DDFF, hard light) and the masked "Ellipse 38" glow
/// (#000360, blur 34, hard light) over it.
class MascotBodyPainter extends CustomPainter {
  const MascotBodyPainter();

  static final Path body = parseSvgPathData('M93.5913 11.9561C86.1199 4.56306 75.8583 0 64.534 0C48.3631 0 34.3588 9.30488 27.5525 22.868C11.4986 28.5744 0 43.9391 0 61.9975C0 69.607 2.04171 76.7382 5.60563 82.8699C5.27822 84.9732 5.10824 87.1288 5.10824 89.3243C5.10824 112.245 23.6332 130.827 46.4849 130.827C46.8976 130.827 47.3088 130.821 47.7185 130.809C54.352 135.347 62.3693 138 71.0045 138C85.1363 138 97.6135 130.894 105.078 120.05C122.459 115.132 135.198 99.1088 135.198 80.1015C135.198 75.4416 134.432 70.9612 133.02 66.7797C134.432 62.5983 135.198 58.1178 135.198 53.4579C135.198 30.5368 116.673 11.9554 93.8213 11.9554L93.7325 11.9556L93.5913 11.9561Z');

  @override
  void paint(Canvas canvas, Size size) {
    final scale = size.width / Mascot.frame.width;
    canvas.scale(scale);
    final bounds = Offset.zero & Mascot.frame;
    canvas.saveLayer(bounds.inflate(40), Paint()..blendMode = BlendMode.hardLight);
    canvas.drawPath(body, Paint()..color = const Color(0xFFD9DDFF));
    canvas.restore();
    canvas.save();
    canvas.clipPath(body);
    canvas.saveLayer(bounds.inflate(40), Paint()..blendMode = BlendMode.hardLight);
    canvas.drawCircle(
      const Offset(67.95, 67.95),
      85.4619,
      Paint()
        ..color = const Color(0xFF000360)
        ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 34.0042),
    );
    canvas.restore();
    canvas.restore();
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

/// The two eye whites of eyes.svg (Ellipse 89 / 90), so lids only cover them.
class _EyesClipper extends CustomClipper<Path> {
  const _EyesClipper();

  @override
  Path getClip(Size size) => Path()
    ..addOval(const Rect.fromLTWH(0, 0, 29.4848, 39.313))
    ..addOval(const Rect.fromLTWH(28.3927, 0, 29.4848, 39.313));

  @override
  bool shouldReclip(covariant CustomClipper<Path> oldClipper) => false;
}

/// Drooping lids for the sad mood, in the body's blue.
class _LidsPainter extends CustomPainter {
  const _LidsPainter();

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()..color = const Color(0xFF1D22C9);
    canvas.drawPath(Path()..moveTo(-2, -8)..lineTo(29.6, -8)..lineTo(27.6, 12)..quadraticBezierTo(14.6, 7, -0.4, 14)..close(), paint);
    canvas.drawPath(Path()..moveTo(27.6, -8)..lineTo(60.6, -8)..lineTo(58.6, 14)..quadraticBezierTo(44.6, 7, 29.6, 12)..close(), paint);
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}
