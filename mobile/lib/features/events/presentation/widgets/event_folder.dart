import 'dart:math' as math;
import 'dart:ui' as ui show Gradient;
import 'dart:ui' show ImageFilter;

import 'package:flutter/material.dart';
import 'package:flutter_svg/flutter_svg.dart';
import 'package:path_drawing/path_drawing.dart';

import '../../../../core/design/photo_thumb.dart';
import '../../../../core/design/tokens.dart';
import '../../../../di/injection_container.dart';
import '../../../gallery/domain/usecases/get_event_photos_usecase.dart';
import '../../domain/entities/event_entity.dart';

/// Loads the ids of an event's newest photos (two for the folder).
typedef EventCoverLoader = Future<List<String>> Function(String eventId);

/// Figma "gallery_folder" (145 × 138): back panel, two tilted photos, frosted
/// front panel tinted with the logo's main colour, and the event logo (its
/// initials until it has one). Then the name and photo count. A press tilts
/// the photos out of the folder.
class EventFolder extends StatefulWidget {
  const EventFolder({super.key, required this.event, this.onTap});

  final EventEntity event;
  final VoidCallback? onTap;

  static const size = Size(145, 138);

  static EventCoverLoader coverLoader = _defaultCovers;
  static final _covers = <String, Future<List<String>>>{};

  static Future<List<String>> _defaultCovers(String eventId) async {
    final result = await sl<GetEventPhotosUseCase>()(GetEventPhotosParams(eventId: eventId, limit: 2));
    return result.fold((_) => const [], (data) => [for (final p in data.items) p.id]);
  }

  static Future<List<String>> covers(String eventId) => _covers.putIfAbsent(eventId, () => coverLoader(eventId));

  @override
  State<EventFolder> createState() => _EventFolderState();
}

class _EventFolderState extends State<EventFolder> with SingleTickerProviderStateMixin {
  late final AnimationController _fan = AnimationController(vsync: this, duration: const Duration(milliseconds: 300));
  late final Animation<double> _t = CurvedAnimation(parent: _fan, curve: const Cubic(0.2, 0.8, 0.2, 1));
  late Future<List<String>> _covers = EventFolder.covers(widget.event.id);

  @override
  void didUpdateWidget(covariant EventFolder oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.event.id != widget.event.id) _covers = EventFolder.covers(widget.event.id);
  }

  @override
  void dispose() {
    _fan.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    final e = widget.event;
    final count = e.photoCount;
    return Semantics(
      button: true,
      label: '${e.name}, $count photo${count == 1 ? '' : 's'}',
      child: GestureDetector(
        onTapDown: (_) => _fan.forward(),
        onTapUp: (_) => _fan.reverse(),
        onTapCancel: _fan.reverse,
        onTap: widget.onTap,
        behavior: HitTestBehavior.opaque,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            AnimatedBuilder(
              animation: _t,
              builder: (context, _) => Transform.scale(
                scale: 1 - .03 * _t.value,
                child: SizedBox.fromSize(
                  size: EventFolder.size,
                  child: FutureBuilder<List<String>>(
                    future: _covers,
                    builder: (context, snap) {
                      final ids = snap.data ?? const <String>[];
                      return _FolderArt(
                        first: ids.isNotEmpty ? ids[0] : null,
                        second: ids.length > 1 ? ids[1] : (ids.isNotEmpty ? ids[0] : null),
                        tint: parseHexColor(e.logoColor),
                        logoUrl: e.logoUrl,
                        name: e.name,
                        live: e.phase() == 'live',
                        fan: _t.value,
                      );
                    },
                  ),
                ),
              ),
            ),
            const SizedBox(height: 12),
            SizedBox(
              width: double.infinity,
              child: Text(e.name, style: MText.lgMedium, maxLines: 1, overflow: TextOverflow.ellipsis, textAlign: TextAlign.center),
            ),
            Text('$count photo${count == 1 ? '' : 's'}', style: MText.xs.copyWith(color: m.mutedForeground)),
          ],
        ),
      ),
    );
  }
}

class _FolderArt extends StatelessWidget {
  const _FolderArt({
    required this.first,
    required this.second,
    required this.tint,
    required this.logoUrl,
    required this.name,
    required this.live,
    required this.fan,
  });

  final String? first;
  final String? second;
  final Color? tint;
  final String? logoUrl;
  final String name;
  final bool live;
  final double fan;

  @override
  Widget build(BuildContext context) {
    const deg = math.pi / 180;
    return Stack(
      clipBehavior: Clip.none,
      children: [
        // Back panel (Figma "Rectangle 76", blur 2) and its white stroke.
        Positioned(
          left: 0,
          top: 10,
          width: 145,
          height: 128,
          child: Stack(
            clipBehavior: Clip.none,
            children: [
              const Positioned.fill(child: CustomPaint(painter: _BackPainter())),
              Positioned.fill(child: SvgPicture.asset('assets/figma/back-stroke.svg', fit: BoxFit.fill)),
            ],
          ),
        ),
        // Two photos tucked in the folder; they fan out on press.
        _Paper(left: 0 - 6 * fan, top: 31 - 8 * fan, width: 91.8, height: 94.6, angle: (-10.69 - 5.3 * fan) * deg, photoId: first),
        _Paper(left: 58 + 6 * fan, top: 26 - 10 * fan, width: 90.1, height: 89.9, angle: (12.65 + 5.35 * fan) * deg, photoId: second),
        // Frosted front panel (Figma "Rectangle 67"), tinted with the logo colour.
        Positioned(
          left: 0,
          top: 51,
          width: 145,
          height: 87,
          child: Stack(
            clipBehavior: Clip.none,
            children: [
              Positioned.fill(
                child: ClipRRect(
                  borderRadius: BorderRadius.circular(18),
                  child: BackdropFilter(filter: ImageFilter.blur(sigmaX: 6, sigmaY: 6), child: const SizedBox.expand()),
                ),
              ),
              const Positioned.fill(child: CustomPaint(painter: _FrontPainter())),
              if (tint != null)
                Positioned.fill(
                  child: DecoratedBox(
                    decoration: BoxDecoration(
                      borderRadius: BorderRadius.circular(18),
                      gradient: LinearGradient(
                        begin: Alignment.topCenter,
                        end: Alignment.bottomCenter,
                        colors: [tint!.withValues(alpha: .22), tint!.withValues(alpha: .55)],
                      ),
                    ),
                  ),
                ),
              Positioned.fill(child: SvgPicture.asset('assets/figma/front-stroke.svg', fit: BoxFit.fill)),
            ],
          ),
        ),
        // Event tag on the front: the logo, or the initials in Figma's label.
        Positioned(
          left: 20,
          top: logoUrl != null ? 71 : 73,
          child: logoUrl != null
              ? DecoratedBox(
                  decoration: const BoxDecoration(boxShadow: [BoxShadow(color: Color(0x40000000), blurRadius: 2, offset: Offset(0, 1))]),
                  child: EventLogo(logoUrl: logoUrl!),
                )
              : Container(
                  constraints: const BoxConstraints(maxWidth: 100),
                  padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 2),
                  decoration: BoxDecoration(color: Colors.white, border: Border.all(color: Colors.black), borderRadius: BorderRadius.circular(2)),
                  child: Text(
                    initials(name),
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: MText.jakarta(13, 13, FontWeight.w800).copyWith(color: Colors.black, letterSpacing: .4, height: 1),
                  ),
                ),
        ),
        if (live) const Positioned(right: 8, bottom: 8, child: LiveBadge()),
      ],
    );
  }
}

class _Paper extends StatelessWidget {
  const _Paper({required this.left, required this.top, required this.width, required this.height, required this.angle, required this.photoId});

  final double left;
  final double top;
  final double width;
  final double height;
  final double angle;
  final String? photoId;

  @override
  Widget build(BuildContext context) {
    return Positioned(
      left: left,
      top: top,
      width: width,
      height: height,
      child: Transform.rotate(
        angle: angle,
        child: DecoratedBox(
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(10.5),
            boxShadow: const [
              BoxShadow(color: Color(0x40092273), offset: Offset(-2, 0), blurRadius: 3.5),
              BoxShadow(color: Color(0x80092273), offset: Offset(3, 4), blurRadius: 10.5, spreadRadius: -2),
            ],
          ),
          child: PhotoThumb(photoId: photoId, radius: 10.5, decodeWidth: 100),
        ),
      ),
    );
  }
}

/// Figma back panel: #E6E9FF with a 2 px layer blur.
class _BackPainter extends CustomPainter {
  const _BackPainter();

  static final _path = parseSvgPathData(
    'M0 18.5507C0 8.3054 8.1232 0 18.1436 0H34.5276C39.3357 0 43.8514 2.36071 46.6665 6.346C47.6031 7.672 48.7415 8.8359 50.0384 9.7936L51.489 10.8648C54.5809 13.1479 58.2979 14.3768 62.1119 14.3768H126.245C136.208 14.3768 144.307 22.5903 144.388 32.7761L144.999 109.298C145.082 119.602 136.935 128 126.856 128H18.1436C8.1232 128 0 119.695 0 109.449V18.5507Z',
  );

  @override
  void paint(Canvas canvas, Size size) {
    canvas.scale(size.width / 145, size.height / 128);
    canvas.drawPath(
      _path,
      Paint()
        ..color = const Color(0xFFE6E9FF)
        ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 2),
    );
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

/// Figma front panel: the grey → sky → orange gradient at 66 %, blurred 5.15,
/// along Figma's gradient handle.
class _FrontPainter extends CustomPainter {
  const _FrontPainter();

  @override
  void paint(Canvas canvas, Size size) {
    canvas.scale(size.width / 145, size.height / 87);
    canvas.drawRRect(
      RRect.fromRectAndRadius(const Rect.fromLTWH(0, 0, 145, 87), const Radius.circular(18.1)),
      Paint()
        ..shader = ui.Gradient.linear(
          const Offset(73, -20.5),
          const Offset(86.58, 99.97),
          const [Color(0xA8E4E6E9), Color(0xA88FD2FF), Color(0xA8FB752D)],
          const [0, .334944, 1],
        )
        ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 5.15),
    );
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

/// "Live" chip with a pulsing dot.
class LiveBadge extends StatefulWidget {
  const LiveBadge({super.key});

  @override
  State<LiveBadge> createState() => _LiveBadgeState();
}

class _LiveBadgeState extends State<LiveBadge> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(vsync: this, duration: const Duration(milliseconds: 1200))..repeat();

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    const green = MColors.success;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
      decoration: BoxDecoration(
        color: Color.alphaBlend(green.withValues(alpha: .1), context.m.background),
        borderRadius: BorderRadius.circular(999),
        border: Border.all(color: green.withValues(alpha: .3)),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          SizedBox.square(
            dimension: 6,
            child: AnimatedBuilder(
              animation: _c,
              builder: (context, _) => Stack(
                clipBehavior: Clip.none,
                alignment: Alignment.center,
                children: [
                  Transform.scale(
                    scale: 1 + _c.value,
                    child: Container(
                      decoration: BoxDecoration(shape: BoxShape.circle, color: green.withValues(alpha: .75 * (1 - _c.value))),
                    ),
                  ),
                  Container(decoration: const BoxDecoration(shape: BoxShape.circle, color: green)),
                ],
              ),
            ),
          ),
          const SizedBox(width: 6),
          Text('Live', style: MText.xs.copyWith(color: green, fontWeight: FontWeight.w500)),
        ],
      ),
    );
  }
}

/// "Micro Club Hackathon" → "MCH"; a single word keeps up to 6 letters.
String initials(String name) {
  final words = name.trim().split(RegExp(r'\s+')).where((w) => RegExp('[a-zA-Z]').hasMatch(w)).toList();
  if (words.isEmpty) return '';
  if (words.length == 1) return words.first.substring(0, math.min(6, words.first.length));
  return words.take(4).map((w) => w[0]).join().toUpperCase();
}
