import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:lucide_icons_flutter/lucide_icons.dart';

import '../../../../core/design/components.dart';
import '../../../../core/design/tokens.dart';
import '../../../../core/router/app_routes.dart';
import '../../../../core/widgets/app_bottom_nav_bar.dart';
import '../../../../di/injection_container.dart';
import '../../domain/entities/photo_entity.dart';
import '../../domain/usecases/get_my_photos_usecase.dart';
import '../widgets/member_photos.dart';

/// Gallery tab: every photo of the member, laid out like Figma's photo list
/// (title, All / Solo / Group / Public, 2-column grid). Favourites and albums
/// are one tap away in the header.
class GalleryScreen extends StatelessWidget {
  const GalleryScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return PhotoListPage(
      title: 'Gallery',
      countLabel: (n, more) => '$n${more ? '+' : ''} photo${n == 1 ? '' : 's'} of you',
      emptyTitle: 'No photos to show here',
      emptyDescription: 'Photos of you appear here once an event’s pictures are processed.',
      emptyAction: (context) => MButton(label: 'Join an event', size: MButtonSize.md, onPressed: () => context.go(AppRoutes.home)),
      actions: (context) => [
        MRoundIconButton(icon: LucideIcons.heart, label: 'Favorites', onTap: () => context.push(AppRoutes.favorites)),
        MRoundIconButton(icon: LucideIcons.folderHeart, label: 'My albums', onTap: () => context.push(AppRoutes.albums)),
      ],
      loader: (offset, limit) async {
        final r = await sl<GetMyPhotosUseCase>()(GetMyPhotosParams(limit: limit, offset: offset));
        return r.fold((f) => throw Exception(f.message), (items) => items);
      },
    );
  }
}

/// A page of photos with the Figma header, filters and grid. Used by Gallery,
/// Favorites and an album.
class PhotoListPage extends StatefulWidget {
  const PhotoListPage({
    super.key,
    required this.title,
    required this.loader,
    required this.countLabel,
    required this.emptyTitle,
    this.emptyDescription,
    this.emptyAction,
    this.actions,
    this.onBack,
    this.albumId,
    this.dropUnfavorited = false,
  });

  final String title;
  final PhotoPageLoader loader;
  final String Function(int count, bool more) countLabel;
  final String emptyTitle;
  final String? emptyDescription;
  final Widget Function(BuildContext context)? emptyAction;
  final List<Widget> Function(BuildContext context)? actions;
  final VoidCallback? onBack;
  final String? albumId;

  /// Favorites: a photo leaves the list when it is unfavourited.
  final bool dropUnfavorited;

  @override
  State<PhotoListPage> createState() => _PhotoListPageState();
}

class _PhotoListPageState extends State<PhotoListPage> {
  late final PhotoPager _pager = PhotoPager(widget.loader)..more();
  PhotoKind _kind = PhotoKind.all;
  bool _newest = true;

  @override
  void dispose() {
    _pager.dispose();
    super.dispose();
  }

  void _changed(PhotoEntity photo) {
    if (widget.dropUnfavorited && !photo.isFavorite) {
      _pager.remove(photo.id);
    } else {
      _pager.replace(photo);
    }
  }

  @override
  Widget build(BuildContext context) {
    final m = context.m;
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
            final counts = countKinds(photos);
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
                        title: widget.title,
                        onBack: widget.onBack,
                        subtitle: photos.isEmpty ? null : widget.countLabel(counts[PhotoKind.all]!, _pager.hasMore),
                        actions: widget.actions?.call(context) ?? const [],
                      ),
                    ),
                    if (_pager.initialLoading)
                      SliverPadding(
                        padding: const EdgeInsets.symmetric(horizontal: 24),
                        sliver: SliverGrid.count(
                          crossAxisCount: 2,
                          crossAxisSpacing: 8,
                          mainAxisSpacing: 12,
                          childAspectRatio: 3 / 2,
                          children: [for (var i = 0; i < 8; i++) const MSkeleton(radius: 4)],
                        ),
                      )
                    else if (_pager.error != null && photos.isEmpty)
                      SliverPadding(
                        padding: const EdgeInsets.all(24),
                        sliver: SliverToBoxAdapter(child: MQueryError(message: 'Couldn’t load your photos.', onRetry: _pager.refresh)),
                      )
                    else if (photos.isEmpty)
                      SliverToBoxAdapter(
                        child: MEmptyState(
                          title: widget.emptyTitle,
                          description: widget.emptyDescription,
                          action: widget.emptyAction?.call(context),
                        ),
                      )
                    else ...[
                      SliverPadding(
                        padding: const EdgeInsets.symmetric(horizontal: 24),
                        sliver: SliverToBoxAdapter(
                          child: PhotoFilters(
                            counts: counts,
                            kind: _kind,
                            more: _pager.hasMore,
                            onKind: (k) => setState(() => _kind = k),
                            newestFirst: _newest,
                            onOrder: () => setState(() => _newest = !_newest),
                          ),
                        ),
                      ),
                      if (ordered.isEmpty && !_pager.hasMore)
                        SliverToBoxAdapter(child: MEmptyState(title: 'No ${_kind.name} photos yet'))
                      else
                        SliverPadding(
                          padding: const EdgeInsets.symmetric(horizontal: 24),
                          sliver: PhotoTileGrid(
                            photos: ordered,
                            albumId: widget.albumId,
                            onOpen: (i) => openPhotoViewer(context, ordered, i, onChanged: _changed, onRemoved: _pager.remove),
                            onChanged: _changed,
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
