import 'dart:io';
import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:go_router/go_router.dart';
import 'package:lucide_icons_flutter/lucide_icons.dart';
import 'package:path_provider/path_provider.dart';
import 'package:share_plus/share_plus.dart';

import '../../../../core/design/components.dart';
import '../../../../core/design/photo_thumb.dart';
import '../../../../core/design/tokens.dart';
import '../../../../core/network/api_client.dart';
import '../../../../core/router/app_routes.dart';
import '../../../../core/widgets/app_bottom_nav_bar.dart';
import '../../../../di/injection_container.dart';
import '../../../gallery/domain/usecases/get_event_photos_usecase.dart';
import '../../../gallery/presentation/widgets/member_photos.dart';
import '../../../member/data/member_api.dart';
import '../../domain/entities/event_entity.dart';
import '../bloc/events_bloc.dart';
import '../widgets/event_folder.dart';

/// Figma ui / event page, one event: back chevron and the name, a line under
/// it, the cover, then the filtered photo grid. "Download all" saves every
/// photo the member can see as one zip.
class EventDetailScreen extends StatelessWidget {
  const EventDetailScreen({super.key, required this.eventId, this.event});

  final String eventId;
  final EventEntity? event;

  @override
  Widget build(BuildContext context) {
    final known = event ?? _find(context.watch<EventsBloc>().state);
    if (known == null) {
      return Scaffold(
        body: SafeArea(
          child: Column(
            children: [
              MPageHeader(title: 'Event', onBack: () => context.go(AppRoutes.events)),
              MEmptyState(
                title: 'You haven’t joined this event, or it no longer exists.',
                action: MButton(label: 'Back to events', size: MButtonSize.md, onPressed: () => context.go(AppRoutes.events)),
              ),
            ],
          ),
        ),
      );
    }
    return EventDetailView(
      event: known,
      loader: (offset, limit) async {
        final r = await sl<GetEventPhotosUseCase>()(GetEventPhotosParams(eventId: known.id, limit: limit, offset: offset));
        return r.fold((f) => throw Exception(f.message), (data) => data.items);
      },
      onBack: () => context.canPop() ? context.pop() : context.go(AppRoutes.events),
    );
  }

  EventEntity? _find(EventsState s) {
    if (s is! EventsLoaded) return null;
    for (final e in [...s.activeEvents, ...s.archivedEvents]) {
      if (e.id == eventId) return e;
    }
    return null;
  }
}

/// The event page layout; [loader] pages the photos (golden tests pass fakes).
class EventDetailView extends StatefulWidget {
  const EventDetailView({super.key, required this.event, required this.loader, required this.onBack});

  final EventEntity event;
  final PhotoPageLoader loader;
  final VoidCallback onBack;

  @override
  State<EventDetailView> createState() => _EventDetailViewState();
}

class _EventDetailViewState extends State<EventDetailView> {
  late final PhotoPager _pager = PhotoPager(widget.loader)..more();
  PhotoKind _kind = PhotoKind.all;
  bool _newest = true;

  @override
  void dispose() {
    _pager.dispose();
    super.dispose();
  }

  String get _dates {
    final e = widget.event;
    if (e.endDate == null || DateUtils.isSameDay(e.eventDate, e.endDate)) return formatDay(e.eventDate);
    return '${formatDay(e.eventDate, year: false)} – ${formatDay(e.endDate!)}';
  }

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    final e = widget.event;
    final phase = e.phase();
    return Scaffold(
      backgroundColor: m.background,
      body: SafeArea(
        bottom: false,
        child: ListenableBuilder(
          listenable: _pager,
          builder: (context, _) {
            final photos = _pager.photos;
            final shown = photos.where((p) => isKind(p, _kind)).toList();
            final ordered = _newest ? shown : shown.reversed.toList();
            return NotificationListener<ScrollNotification>(
              onNotification: (n) {
                if (n.metrics.extentAfter < 800) _pager.more();
                return false;
              },
              child: RefreshIndicator(
                onRefresh: _pager.refresh,
                color: m.primary,
                child: CustomScrollView(
                  physics: const AlwaysScrollableScrollPhysics(),
                  slivers: [
                    SliverToBoxAdapter(
                      child: MPageHeader(
                        title: e.name,
                        onBack: widget.onBack,
                        subtitle: e.description?.isNotEmpty == true
                            ? '${e.description} · $_dates'
                            : 'Your favorite moments from ${e.name} are here · $_dates',
                        actions: [
                          if (phase == 'live') const LiveBadge(),
                          DownloadAllButton(event: e),
                        ],
                      ),
                    ),
                    SliverPadding(
                      padding: const EdgeInsets.symmetric(horizontal: 24),
                      sliver: SliverToBoxAdapter(child: _Cover(event: e, firstPhoto: photos.isEmpty ? null : photos.first.id, loading: _pager.initialLoading)),
                    ),
                    if (_pager.initialLoading)
                      SliverPadding(
                        padding: const EdgeInsets.symmetric(horizontal: 24),
                        sliver: SliverGrid.count(
                          crossAxisCount: 2,
                          crossAxisSpacing: 8,
                          mainAxisSpacing: 8,
                          childAspectRatio: 3 / 2,
                          children: [for (var i = 0; i < 6; i++) const MSkeleton(radius: 4)],
                        ),
                      )
                    else if (_pager.error != null && photos.isEmpty)
                      SliverPadding(
                        padding: const EdgeInsets.all(24),
                        sliver: SliverToBoxAdapter(child: MQueryError(message: 'Couldn’t load the photos.', onRetry: _pager.refresh)),
                      )
                    else if (photos.isEmpty)
                      const SliverToBoxAdapter(child: MEmptyState(title: 'No photos to show here yet'))
                    else ...[
                      SliverPadding(
                        padding: const EdgeInsets.symmetric(horizontal: 24),
                        sliver: SliverToBoxAdapter(
                          child: PhotoFilters(
                            counts: countKinds(photos),
                            kind: _kind,
                            more: _pager.hasMore,
                            onKind: (k) => setState(() => _kind = k),
                            newestFirst: _newest,
                            onOrder: () => setState(() => _newest = !_newest),
                          ),
                        ),
                      ),
                      if (ordered.isEmpty && !_pager.hasMore)
                        const SliverToBoxAdapter(child: MEmptyState(title: 'No photos match this filter'))
                      else
                        SliverPadding(
                          padding: const EdgeInsets.symmetric(horizontal: 24),
                          sliver: PhotoTileGrid(
                            photos: ordered,
                            onOpen: (i) => openPhotoViewer(context, ordered, i, onChanged: _pager.replace, onRemoved: _pager.remove),
                            onChanged: _pager.replace,
                            onRemoved: _pager.remove,
                          ),
                        ),
                      if (_pager.hasMore)
                        const SliverToBoxAdapter(
                          child: SizedBox(height: 64, child: Center(child: SizedBox.square(dimension: 20, child: CircularProgressIndicator(strokeWidth: 2)))),
                        ),
                    ],
                    const SliverToBoxAdapter(child: SizedBox(height: AppBottomNavBar.reserved)),
                  ],
                ),
              ),
            );
          },
        ),
      ),
    );
  }
}

/// Figma banner under the title: the event's cover (or newest photo), wide
/// and rounded, with the logo on a frosted chip tinted with its colour.
class _Cover extends StatelessWidget {
  const _Cover({required this.event, required this.firstPhoto, required this.loading});

  final EventEntity event;
  final String? firstPhoto;
  final bool loading;

  @override
  Widget build(BuildContext context) {
    final id = event.coverPhotoId ?? firstPhoto;
    if (id == null && !loading) return const SizedBox.shrink();
    final tint = parseHexColor(event.logoColor);
    return Padding(
      padding: const EdgeInsets.only(bottom: 20),
      child: AspectRatio(
        aspectRatio: MediaQuery.sizeOf(context).width >= 760 ? 4 : 2.2,
        child: Stack(
          fit: StackFit.expand,
          children: [
            id == null ? const MSkeleton() : PhotoThumb(photoId: id, radius: MRadius.lg),
            if (tint != null)
              DecoratedBox(
                decoration: BoxDecoration(
                  borderRadius: BorderRadius.circular(MRadius.lg),
                  gradient: LinearGradient(
                    begin: Alignment.topCenter,
                    end: Alignment.bottomCenter,
                    colors: [tint.withValues(alpha: 0), tint.withValues(alpha: .45)],
                  ),
                ),
              ),
            if (event.logoUrl != null)
              Positioned(
                left: 12,
                bottom: 12,
                child: Container(
                  padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 6),
                  decoration: BoxDecoration(color: Colors.white.withValues(alpha: .85), borderRadius: BorderRadius.circular(MRadius.md)),
                  child: EventLogo(logoUrl: event.logoUrl!, height: 24, maxWidth: 80),
                ),
              ),
          ],
        ),
      ),
    );
  }
}

/// "Download all": the whole event as one zip, then the share sheet to keep
/// it (Files, Drive…). A ring shows the progress; tap again to cancel.
class DownloadAllButton extends StatefulWidget {
  const DownloadAllButton({super.key, required this.event});

  final EventEntity event;

  @override
  State<DownloadAllButton> createState() => _DownloadAllButtonState();
}

class _DownloadAllButtonState extends State<DownloadAllButton> {
  bool _busy = false;
  double? _progress;
  bool _cancelled = false;

  Future<void> _start() async {
    if (_busy) {
      setState(() => _cancelled = true);
      return;
    }
    setState(() => (_busy = true, _progress = null, _cancelled = false));
    final name = widget.event.name.replaceAll(RegExp(r'[^\w\- ]+'), '').trim();
    try {
      final dir = await getTemporaryDirectory();
      final file = File('${dir.path}/${name.isEmpty ? 'Event' : name}.zip');
      await sl<MemberApi>().downloadEvent(
        widget.event.id,
        file,
        onProgress: (got, total) {
          if (total != null && total > 0 && mounted) setState(() => _progress = got / total);
        },
        isCancelled: () => _cancelled,
      );
      if (!mounted) return;
      final box = context.findRenderObject() as RenderBox?;
      await Share.shareXFiles(
        [XFile(file.path, mimeType: 'application/zip')],
        subject: widget.event.name,
        sharePositionOrigin: box == null ? null : box.localToGlobal(Offset.zero) & box.size,
      );
    } on DownloadCancelled {
      // The member stopped it.
    } catch (e) {
      if (mounted) showMToast(context, 'Couldn’t download the event. Try again.', error: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    return Semantics(
      button: true,
      label: _busy ? 'Cancel the download' : 'Download all photos of this event',
      child: GestureDetector(
        onTap: _start,
        child: Container(
          width: 40,
          height: 40,
          decoration: BoxDecoration(color: m.muted, shape: BoxShape.circle, border: Border.all(color: m.border, width: .6)),
          alignment: Alignment.center,
          child: AnimatedSwitcher(
            duration: const Duration(milliseconds: 200),
            child: !_busy
                ? Icon(LucideIcons.download, key: const ValueKey('icon'), size: 20, color: m.primary)
                : _progress == null
                ? SizedBox.square(
                    key: const ValueKey('spin'),
                    dimension: 22,
                    child: CircularProgressIndicator(strokeWidth: 3, color: m.primary, backgroundColor: m.secondary),
                  )
                : SizedBox.square(
                    key: const ValueKey('ring'),
                    dimension: 26,
                    child: TweenAnimationBuilder<double>(
                      tween: Tween(end: _progress ?? 0),
                      duration: const Duration(milliseconds: 200),
                      builder: (context, v, _) => CustomPaint(
                        painter: _RingPainter(progress: v, track: m.secondary, color: m.primary),
                        child: Center(child: Icon(LucideIcons.x, size: 12, color: m.primary)),
                      ),
                    ),
                  ),
          ),
        ),
      ),
    );
  }
}

class _RingPainter extends CustomPainter {
  _RingPainter({required this.progress, required this.track, required this.color});

  final double progress;
  final Color track;
  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    final rect = (Offset.zero & size).deflate(1.5);
    final stroke = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 3
      ..strokeCap = StrokeCap.round;
    canvas.drawArc(rect, 0, 2 * math.pi, false, stroke..color = track);
    canvas.drawArc(rect, -math.pi / 2, 2 * math.pi * progress, false, stroke..color = color);
  }

  @override
  bool shouldRepaint(covariant _RingPainter old) => old.progress != progress || old.color != color;
}

const _months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

/// "4 Dec 2026" (or "4 Dec").
String formatDay(DateTime d, {bool year = true}) => '${d.day} ${_months[d.month - 1]}${year ? ' ${d.year}' : ''}';
