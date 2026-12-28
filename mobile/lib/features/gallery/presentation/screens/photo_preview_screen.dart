import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:lucide_icons_flutter/lucide_icons.dart';
import 'package:photo_view/photo_view.dart';
import 'package:photo_view/photo_view_gallery.dart';

import '../../../../core/design/photo_thumb.dart';
import '../../../../core/design/tokens.dart';
import '../../domain/entities/photo_entity.dart';
import '../../domain/entities/photo_image_size.dart';
import '../widgets/member_photos.dart';

/// Full-screen photo viewer: swipe between photos, pinch to zoom, tap to hide
/// the bars. The bottom bar downloads, shares, favourites and files the photo
/// into an album.
class PhotoPreviewScreen extends StatefulWidget {
  final List<String> photoIds;

  /// The photos themselves, when known (favourite state for the bar).
  final List<PhotoEntity>? photos;

  /// Already-cached paths (the grid's thumbnails), shown while the medium
  /// copy loads.
  final Map<String, String> initialPaths;
  final int initialIndex;
  final ValueChanged<PhotoEntity>? onChanged;

  /// The member said the photo is not them: it left their photos.
  final ValueChanged<String>? onRemoved;

  const PhotoPreviewScreen({
    super.key,
    required this.photoIds,
    required this.initialIndex,
    this.photos,
    this.initialPaths = const {},
    this.onChanged,
    this.onRemoved,
  });

  @override
  State<PhotoPreviewScreen> createState() => _PhotoPreviewScreenState();
}

class _PhotoPreviewScreenState extends State<PhotoPreviewScreen> {
  late final PageController _pageController = PageController(initialPage: widget.initialIndex);
  late int _index = widget.initialIndex;
  late final List<PhotoEntity>? _photos = widget.photos == null ? null : List.of(widget.photos!);
  final Map<String, String?> _mediumPaths = {};
  final Map<String, String?> _thumbPaths = {};
  bool _chrome = true;

  @override
  void initState() {
    super.initState();
    _thumbPaths.addAll(widget.initialPaths);
    _load(widget.photoIds[_index]);
  }

  @override
  void dispose() {
    _pageController.dispose();
    super.dispose();
  }

  /// The grid only keeps thumbnails; a full-screen view asks for the medium
  /// copy once per photo (the disk cache makes repeats free).
  Future<void> _load(String id) async {
    if (!_thumbPaths.containsKey(id)) {
      PhotoThumb.resolve(id).then((p) => mounted ? setState(() => _thumbPaths[id] = p) : null);
    }
    if (_mediumPaths.containsKey(id)) return;
    _mediumPaths[id] = null;
    final path = await PhotoThumb.resolve(id, PhotoImageSize.medium);
    if (mounted) setState(() => _mediumPaths[id] = path);
  }

  PhotoEntity? get _current => _photos?[_index];

  Future<void> _favorite() async {
    final p = _current;
    if (p == null) return;
    final updated = await PhotoActions.toggleFavorite(context, p);
    if (updated == null || !mounted) return;
    setState(() => _photos![_index] = updated);
    widget.onChanged?.call(updated);
  }

  Future<void> _notMe() async {
    final id = widget.photoIds[_index];
    if (!await PhotoActions.reportNotMe(context, id) || !mounted) return;
    widget.onRemoved?.call(id);
    Navigator.of(context).pop();
  }

  @override
  Widget build(BuildContext context) {
    final id = widget.photoIds[_index];
    final fav = _current?.isFavorite ?? false;
    return AnnotatedRegion<SystemUiOverlayStyle>(
      value: SystemUiOverlayStyle.light,
      child: Scaffold(
        backgroundColor: Colors.black,
        body: Stack(
          children: [
            GestureDetector(
              onTap: () => setState(() => _chrome = !_chrome),
              child: PhotoViewGallery.builder(
                pageController: _pageController,
                itemCount: widget.photoIds.length,
                onPageChanged: (i) {
                  setState(() => _index = i);
                  _load(widget.photoIds[i]);
                },
                builder: (context, i) {
                  final pid = widget.photoIds[i];
                  final path = _mediumPaths[pid] ?? _thumbPaths[pid];
                  if (path == null) {
                    return PhotoViewGalleryPageOptions.customChild(
                      child: const Center(child: CircularProgressIndicator(color: Colors.white, strokeWidth: 2)),
                      minScale: PhotoViewComputedScale.contained,
                      maxScale: PhotoViewComputedScale.covered * 3,
                    );
                  }
                  return PhotoViewGalleryPageOptions(
                    imageProvider: FileImage(File(path)),
                    minScale: PhotoViewComputedScale.contained,
                    maxScale: PhotoViewComputedScale.covered * 3,
                    heroAttributes: PhotoViewHeroAttributes(tag: pid),
                  );
                },
                backgroundDecoration: const BoxDecoration(color: Colors.black),
              ),
            ),
            // Top bar: close and the position.
            AnimatedPositioned(
              duration: const Duration(milliseconds: 220),
              curve: Curves.easeOut,
              top: _chrome ? 0 : -100,
              left: 0,
              right: 0,
              child: _Bar(
                top: true,
                child: Row(
                  children: [
                    _BarButton(icon: LucideIcons.x, label: 'Close', onTap: () => Navigator.of(context).pop()),
                    Expanded(
                      child: Text(
                        widget.photoIds.length > 1 ? '${_index + 1} / ${widget.photoIds.length}' : '',
                        textAlign: TextAlign.center,
                        style: MText.smSemibold.copyWith(color: Colors.white),
                      ),
                    ),
                    if ((_current?.linkedToMe ?? false) && widget.onRemoved != null)
                      _BarButton(icon: LucideIcons.userX, label: 'Not me', onTap: _notMe)
                    else
                      const SizedBox(width: 64),
                  ],
                ),
              ),
            ),
            // Bottom actions.
            AnimatedPositioned(
              duration: const Duration(milliseconds: 220),
              curve: Curves.easeOut,
              bottom: _chrome ? 0 : -120,
              left: 0,
              right: 0,
              child: _Bar(
                top: false,
                child: Row(
                  mainAxisAlignment: MainAxisAlignment.spaceEvenly,
                  children: [
                    _BarButton(icon: LucideIcons.download, label: 'Download', onTap: () => PhotoActions.save(context, id)),
                    _BarButton(icon: LucideIcons.share, label: 'Share', onTap: () => PhotoActions.share(context, id)),
                    if (_photos != null)
                      _BarButton(
                        icon: LucideIcons.heart,
                        label: fav ? 'Unfavorite' : 'Favorite',
                        active: fav,
                        onTap: _favorite,
                      ),
                    _BarButton(icon: LucideIcons.folderPlus, label: 'Album', onTap: () => PhotoActions.addToAlbum(context, [id])),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _Bar extends StatelessWidget {
  const _Bar({required this.top, required this.child});

  final bool top;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    return DecoratedBox(
      decoration: BoxDecoration(
        gradient: LinearGradient(
          begin: top ? Alignment.topCenter : Alignment.bottomCenter,
          end: top ? Alignment.bottomCenter : Alignment.topCenter,
          colors: const [MColors.photoBarScrim, MColors.photoBarScrimClear],
        ),
      ),
      child: SafeArea(
        top: top,
        bottom: !top,
        child: Padding(padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 10), child: child),
      ),
    );
  }
}

class _BarButton extends StatelessWidget {
  const _BarButton({required this.icon, required this.label, required this.onTap, this.active = false});

  final IconData icon;
  final String label;
  final VoidCallback onTap;
  final bool active;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      button: true,
      label: label,
      child: InkResponse(
        onTap: onTap,
        radius: 28,
        child: SizedBox(
          width: 64,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              AnimatedSwitcher(
                duration: const Duration(milliseconds: 200),
                transitionBuilder: (c, a) => ScaleTransition(scale: a, child: c),
                child: Icon(
                  icon,
                  key: ValueKey(active),
                  size: 22,
                  color: active ? context.m.favoriteHeart : Colors.white,
                ),
              ),
              const SizedBox(height: 4),
              Text(label, style: MText.xs.copyWith(color: Colors.white)),
            ],
          ),
        ),
      ),
    );
  }
}
