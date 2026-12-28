import 'dart:async';

import 'package:flutter/material.dart';
import 'package:gal/gal.dart';
import 'package:lucide_icons_flutter/lucide_icons.dart';
import 'package:share_plus/share_plus.dart';

import '../../../../core/design/components.dart';
import '../../../../core/design/photo_thumb.dart';
import '../../../../core/design/tokens.dart';
import '../../../../di/injection_container.dart';
import '../../../member/data/member_api.dart';
import '../../../member/data/member_models.dart';
import '../../domain/entities/photo_entity.dart';
import '../../domain/entities/photo_image_size.dart';
import '../screens/photo_preview_screen.dart';

// ── Filters ─────────────────────────────────────────────────────────────────

enum PhotoKind { all, solo, group, public }

bool isKind(PhotoEntity p, PhotoKind kind) => switch (kind) {
  PhotoKind.all => true,
  PhotoKind.solo => p.faceCount <= 1,
  PhotoKind.group => p.faceCount > 1,
  PhotoKind.public => p.visibility == PhotoVisibility.public,
};

Map<PhotoKind, int> countKinds(List<PhotoEntity> photos) => {
  for (final k in PhotoKind.values) k: photos.where((p) => isKind(p, k)).length,
};

/// Figma photo filter row: All / Solo / Group / Public with counts in a muted
/// strip, and the order button on the right.
class PhotoFilters extends StatelessWidget {
  const PhotoFilters({
    super.key,
    required this.counts,
    required this.kind,
    required this.onKind,
    required this.newestFirst,
    required this.onOrder,
    this.more = false,
  });

  final Map<PhotoKind, int> counts;
  final PhotoKind kind;
  final ValueChanged<PhotoKind> onKind;
  final bool newestFirst;
  final VoidCallback onOrder;
  final bool more;

  static const _labels = {PhotoKind.all: 'All', PhotoKind.solo: 'Solo', PhotoKind.group: 'Group', PhotoKind.public: 'Public'};

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    return Padding(
      padding: const EdgeInsets.only(bottom: 16),
      child: Row(
        children: [
          Expanded(
            child: Container(
              height: 36,
              padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 4),
              decoration: BoxDecoration(color: m.muted, borderRadius: BorderRadius.circular(MRadius.lg)),
              child: ListView(
                scrollDirection: Axis.horizontal,
                children: [
                  for (final k in PhotoKind.values)
                    Padding(
                      padding: const EdgeInsets.only(right: 4),
                      child: Semantics(
                        selected: k == kind,
                        button: true,
                        child: GestureDetector(
                          onTap: () => onKind(k),
                          child: AnimatedContainer(
                            duration: const Duration(milliseconds: 200),
                            height: 28,
                            padding: const EdgeInsets.symmetric(horizontal: 8),
                            alignment: Alignment.center,
                            decoration: BoxDecoration(
                              color: k == kind ? m.accent : Colors.transparent,
                              borderRadius: BorderRadius.circular(MRadius.md),
                              border: Border.all(color: k == kind ? m.border : Colors.transparent),
                            ),
                            child: Text(
                              '${_labels[k]} (${counts[k] ?? 0}${more ? '+' : ''})',
                              style: MText.xs.copyWith(
                                fontWeight: FontWeight.w500,
                                color: k == kind ? m.accentForeground : m.foreground,
                              ),
                            ),
                          ),
                        ),
                      ),
                    ),
                ],
              ),
            ),
          ),
          const SizedBox(width: 8),
          Semantics(
            button: true,
            label: newestFirst ? 'Newest first. Show oldest first' : 'Oldest first. Show newest first',
            child: GestureDetector(
              onTap: onOrder,
              behavior: HitTestBehavior.opaque,
              child: SizedBox.square(
                dimension: 36,
                child: AnimatedRotation(
                  turns: newestFirst ? 0 : .5,
                  duration: const Duration(milliseconds: 250),
                  child: Icon(LucideIcons.arrowDownWideNarrow, size: 20, color: m.primary),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

// ── Paging ──────────────────────────────────────────────────────────────────

typedef PhotoPageLoader = Future<List<PhotoEntity>> Function(int offset, int limit);

/// Loads a photo list page by page (50 at a time) and keeps it.
class PhotoPager extends ChangeNotifier {
  PhotoPager(this._load, {this.pageSize = 50});

  final PhotoPageLoader _load;
  final int pageSize;

  final List<PhotoEntity> photos = [];
  bool loading = false;
  bool hasMore = true;
  Object? error;
  bool get initialLoading => loading && photos.isEmpty;

  Future<void> refresh() async {
    photos.clear();
    hasMore = true;
    error = null;
    await more();
  }

  Future<void> more() async {
    if (loading || !hasMore) return;
    loading = true;
    error = null;
    notifyListeners();
    try {
      final page = await _load(photos.length, pageSize);
      photos.addAll(page);
      hasMore = page.length == pageSize;
    } catch (e) {
      error = e;
    } finally {
      loading = false;
      notifyListeners();
    }
  }

  void replace(PhotoEntity photo) {
    final i = photos.indexWhere((p) => p.id == photo.id);
    if (i == -1) return;
    photos[i] = photo;
    notifyListeners();
  }

  void remove(String id) {
    photos.removeWhere((p) => p.id == id);
    notifyListeners();
  }
}

// ── Grid ────────────────────────────────────────────────────────────────────

/// Figma photo grid as a sliver: 2 columns on a phone (more on a tablet),
/// 3:2 tiles with small corners and a "…" menu under each.
class PhotoTileGrid extends StatelessWidget {
  const PhotoTileGrid({
    super.key,
    required this.photos,
    required this.onOpen,
    this.onChanged,
    this.onRemoved,
    this.albumId,
  });

  final List<PhotoEntity> photos;
  final void Function(int index) onOpen;

  /// A photo changed (favourite toggled).
  final ValueChanged<PhotoEntity>? onChanged;

  /// A photo left this list (removed from the album).
  final ValueChanged<String>? onRemoved;

  /// Set inside an album: the menu offers "Remove from album".
  final String? albumId;

  @override
  Widget build(BuildContext context) {
    final width = MediaQuery.sizeOf(context).width;
    final columns = width >= 1100 ? 5 : width >= 840 ? 4 : width >= 600 ? 3 : 2;
    return SliverGrid.builder(
      gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(
        crossAxisCount: columns,
        crossAxisSpacing: 8,
        mainAxisSpacing: 4,
        // 3:2 photo plus the 20 px menu row.
        mainAxisExtent: (width - 54 - 8 * (columns - 1)) / columns * 2 / 3 + 20,
      ),
      itemCount: photos.length,
      itemBuilder: (context, i) => MRiseIn(
        delay: Duration(milliseconds: 30 * (i % 10)),
        offset: 8,
        child: _Tile(
          photo: photos[i],
          index: i,
          onOpen: () => onOpen(i),
          onChanged: onChanged,
          onRemoved: onRemoved,
          albumId: albumId,
        ),
      ),
    );
  }
}

class _Tile extends StatelessWidget {
  const _Tile({required this.photo, required this.index, required this.onOpen, this.onChanged, this.onRemoved, this.albumId});

  final PhotoEntity photo;
  final int index;
  final VoidCallback onOpen;
  final ValueChanged<PhotoEntity>? onChanged;
  final ValueChanged<String>? onRemoved;
  final String? albumId;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Expanded(
          child: Semantics(
            button: true,
            label: 'Open photo ${index + 1}',
            child: GestureDetector(
              onTap: onOpen,
              child: Hero(
                tag: photo.id,
                child: Stack(
                  fit: StackFit.expand,
                  children: [
                    LayoutBuilder(builder: (context, c) => PhotoThumb(photoId: photo.id, radius: 4, decodeWidth: c.maxWidth)),
                    if (photo.isFavorite)
                      Positioned(
                        right: 6,
                        top: 6,
                        child: Icon(LucideIcons.heart, size: 16, color: Colors.white, shadows: const [Shadow(blurRadius: 4, color: MColors.favoriteShadow)]),
                      ),
                  ],
                ),
              ),
            ),
          ),
        ),
        SizedBox(
          height: 20,
          child: Align(
            alignment: Alignment.centerRight,
            child: PhotoMenuButton(
              photo: photo,
              onOpen: onOpen,
              onChanged: onChanged,
              onRemoved: onRemoved,
              albumId: albumId,
              color: m.foreground,
            ),
          ),
        ),
      ],
    );
  }
}

/// The "…" under a tile: Open, Download, Share, Favourite, Add to album.
class PhotoMenuButton extends StatelessWidget {
  const PhotoMenuButton({
    super.key,
    required this.photo,
    this.onOpen,
    this.onChanged,
    this.onRemoved,
    this.albumId,
    this.color,
    this.icon = LucideIcons.ellipsis,
  });

  final PhotoEntity photo;
  final VoidCallback? onOpen;
  final ValueChanged<PhotoEntity>? onChanged;
  final ValueChanged<String>? onRemoved;
  final String? albumId;
  final Color? color;
  final IconData icon;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    PopupMenuItem<String> item(String value, IconData icon, String label, {bool danger = false}) => PopupMenuItem(
      value: value,
      height: 40,
      child: Row(
        children: [
          Icon(icon, size: 16, color: danger ? m.destructive : m.foreground),
          const SizedBox(width: 8),
          Text(label, style: MText.sm.copyWith(color: danger ? m.destructive : m.foreground)),
        ],
      ),
    );
    return PopupMenuButton<String>(
      tooltip: 'Photo options',
      padding: EdgeInsets.zero,
      color: m.card,
      elevation: 4,
      shadowColor: MColors.popupShadow,
      surfaceTintColor: Colors.transparent,
      position: PopupMenuPosition.under,
      constraints: const BoxConstraints(minWidth: 176),
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(MRadius.lg), side: BorderSide(color: m.border)),
      onSelected: (value) => switch (value) {
        'open' => onOpen?.call(),
        'download' => PhotoActions.save(context, photo.id),
        'share' => PhotoActions.share(context, photo.id),
        'favorite' => PhotoActions.toggleFavorite(context, photo).then((p) => p == null ? null : onChanged?.call(p)),
        'album' => PhotoActions.addToAlbum(context, [photo.id]),
        'remove' => PhotoActions.removeFromAlbum(context, albumId!, photo.id).then((ok) => ok ? onRemoved?.call(photo.id) : null),
        'not_me' => PhotoActions.reportNotMe(context, photo.id).then((ok) => ok ? onRemoved?.call(photo.id) : null),
        _ => null,
      },
      itemBuilder: (_) => [
        if (onOpen != null) item('open', LucideIcons.maximize2, 'Open'),
        item('download', LucideIcons.download, 'Download'),
        item('share', LucideIcons.share, 'Share'),
        item('favorite', photo.isFavorite ? LucideIcons.heartOff : LucideIcons.heart, photo.isFavorite ? 'Remove from favorites' : 'Add to favorites'),
        item('album', LucideIcons.folderPlus, 'Add to album'),
        if (albumId != null) item('remove', LucideIcons.folderMinus, 'Remove from album', danger: true),
        if (photo.linkedToMe && onRemoved != null) item('not_me', LucideIcons.userX, 'This isn’t me', danger: true),
      ],
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 2),
        child: Icon(icon, size: 16, color: color ?? m.foreground, semanticLabel: 'Photo options'),
      ),
    );
  }
}

/// Opens the full-screen viewer on [photos] at [index]. [onRemoved]: the
/// member said a photo is not them, so it leaves the list.
Future<void> openPhotoViewer(
  BuildContext context,
  List<PhotoEntity> photos,
  int index, {
  ValueChanged<PhotoEntity>? onChanged,
  ValueChanged<String>? onRemoved,
}) {
  return Navigator.of(context).push(
    PageRouteBuilder(
      opaque: false,
      transitionDuration: const Duration(milliseconds: 280),
      reverseTransitionDuration: const Duration(milliseconds: 220),
      pageBuilder: (_, _, _) => PhotoPreviewScreen(
        photoIds: [for (final p in photos) p.id],
        photos: photos,
        initialIndex: index,
        onChanged: onChanged,
        onRemoved: onRemoved,
      ),
      transitionsBuilder: (_, a, _, child) => FadeTransition(opacity: a, child: child),
    ),
  );
}

// ── Actions ─────────────────────────────────────────────────────────────────

abstract final class PhotoActions {
  /// Saves the original to the phone's photo library.
  static Future<void> save(BuildContext context, String photoId) async {
    try {
      if (!await Gal.hasAccess(toAlbum: true) && !await Gal.requestAccess(toAlbum: true)) {
        if (context.mounted) showMToast(context, 'Allow MultiAI to add photos to save it.', error: true);
        return;
      }
      final path = await PhotoThumb.resolve(photoId, PhotoImageSize.original);
      if (path == null) throw Exception('download failed');
      await Gal.putImage(path, album: 'MultiAI');
      if (context.mounted) showMToast(context, 'Saved to your photos');
    } catch (_) {
      if (context.mounted) showMToast(context, 'Couldn’t save the photo. Try again.', error: true);
    }
  }

  static Future<void> share(BuildContext context, String photoId) async {
    final box = context.findRenderObject() as RenderBox?;
    try {
      final path = await PhotoThumb.resolve(photoId, PhotoImageSize.medium);
      if (path == null) throw Exception('download failed');
      await Share.shareXFiles(
        [XFile(path)],
        sharePositionOrigin: box == null ? null : box.localToGlobal(Offset.zero) & box.size,
      );
    } catch (_) {
      if (context.mounted) showMToast(context, 'Couldn’t share the photo.', error: true);
    }
  }

  /// Flips the favourite on the server; returns the updated photo.
  static Future<PhotoEntity?> toggleFavorite(BuildContext context, PhotoEntity photo) async {
    final next = !photo.isFavorite;
    try {
      await sl<MemberApi>().setFavorite(photo.id, next);
      if (context.mounted) showMToast(context, next ? 'Added to favorites' : 'Removed from favorites');
      return _withFavorite(photo, next);
    } catch (_) {
      if (context.mounted) showMToast(context, 'Couldn’t update favorites.', error: true);
      return null;
    }
  }

  static Future<bool> removeFromAlbum(BuildContext context, String albumId, String photoId) async {
    try {
      await sl<MemberApi>().removeFromAlbum(albumId, [photoId]);
      if (context.mounted) showMToast(context, 'Removed from the album');
      return true;
    } catch (_) {
      if (context.mounted) showMToast(context, 'Couldn’t remove the photo.', error: true);
      return false;
    }
  }

  /// "This isn't me": after a confirmation the photo leaves the member's
  /// photos (the others on it keep it). True when it is gone.
  static Future<bool> reportNotMe(BuildContext context, String photoId) async {
    final go = await showMDialog<bool>(
      context,
      icon: LucideIcons.userX,
      tone: MDialogTone.destructive,
      title: 'This isn’t you?',
      description: 'It leaves your photos and won’t be shown to you again. The others in it keep it.',
      actions: (ctx) => [
        MButton(label: 'Cancel', variant: MButtonVariant.secondary, size: MButtonSize.md, onPressed: () => Navigator.pop(ctx, false)),
        MButton(label: 'Remove', variant: MButtonVariant.destructive, size: MButtonSize.md, onPressed: () => Navigator.pop(ctx, true)),
      ],
    );
    if (go != true) return false;
    try {
      await sl<MemberApi>().reportNotMe(photoId);
      if (context.mounted) showMToast(context, 'Removed from your photos');
      return true;
    } catch (_) {
      if (context.mounted) showMToast(context, 'Couldn’t remove the photo. Try again.', error: true);
      return false;
    }
  }

  /// Sheet listing the member's albums, plus "New album".
  static Future<void> addToAlbum(BuildContext context, List<String> photoIds) async {
    await showMSheet<void>(
      context,
      title: 'Add to album',
      description: photoIds.length == 1 ? null : '${photoIds.length} photos',
      builder: (sheet) => _AlbumPicker(photoIds: photoIds),
    );
  }

  static PhotoEntity _withFavorite(PhotoEntity p, bool favorite) => PhotoEntity(
    id: p.id,
    eventId: p.eventId,
    visibility: p.visibility,
    status: p.status,
    takenAt: p.takenAt,
    dayNumber: p.dayNumber,
    createdAt: p.createdAt,
    faceCount: p.faceCount,
    isFavorite: favorite,
    linkedToMe: p.linkedToMe,
    localPath: p.localPath,
  );
}

class _AlbumPicker extends StatefulWidget {
  const _AlbumPicker({required this.photoIds});

  final List<String> photoIds;

  @override
  State<_AlbumPicker> createState() => _AlbumPickerState();
}

class _AlbumPickerState extends State<_AlbumPicker> {
  late Future<List<MemberAlbum>> _albums = sl<MemberApi>().albums();
  final _name = TextEditingController();
  String? _busy;
  String? _error;

  @override
  void dispose() {
    _name.dispose();
    super.dispose();
  }

  Future<void> _add(MemberAlbum album) async {
    setState(() => _busy = album.id);
    try {
      await sl<MemberApi>().addToAlbum(album.id, widget.photoIds);
      if (!mounted) return;
      Navigator.of(context).pop();
      showMToast(context, 'Added to ${album.name}');
    } catch (_) {
      setState(() {
        _busy = null;
        _error = 'Couldn’t add to ${album.name}.';
      });
    }
  }

  Future<void> _create() async {
    final name = _name.text.trim();
    if (name.isEmpty) return;
    setState(() => _busy = 'new');
    try {
      final album = await sl<MemberApi>().createAlbum(name);
      await _add(album);
    } catch (_) {
      setState(() {
        _busy = null;
        _error = 'Couldn’t create the album.';
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    return FutureBuilder<List<MemberAlbum>>(
      future: _albums,
      builder: (context, snap) {
        if (snap.connectionState != ConnectionState.done) {
          return Column(children: [for (var i = 0; i < 3; i++) const Padding(padding: EdgeInsets.only(bottom: 8), child: MSkeleton(height: 48))]);
        }
        if (snap.hasError) {
          return MQueryError(message: 'Couldn’t load your albums.', onRetry: () => setState(() => _albums = sl<MemberApi>().albums()));
        }
        final albums = snap.data!;
        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            for (final a in albums)
              ListTile(
                contentPadding: const EdgeInsets.symmetric(horizontal: 4),
                leading: SizedBox.square(
                  dimension: 44,
                  child: PhotoThumb(photoId: a.coverPhotoIds.isEmpty ? null : a.coverPhotoIds.first, radius: MRadius.md, decodeWidth: 44),
                ),
                title: Text(a.name, style: MText.mdMedium),
                subtitle: Text('${a.photoCount} photo${a.photoCount == 1 ? '' : 's'}', style: MText.xs.copyWith(color: m.mutedForeground)),
                trailing: _busy == a.id
                    ? const SizedBox.square(dimension: 18, child: CircularProgressIndicator(strokeWidth: 2))
                    : Icon(LucideIcons.plus, size: 18, color: m.primary),
                onTap: _busy == null ? () => _add(a) : null,
              ),
            const SizedBox(height: 12),
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Expanded(
                  child: MInput(
                    hint: 'New album name',
                    icon: LucideIcons.folderPlus,
                    controller: _name,
                    textCapitalization: TextCapitalization.sentences,
                    onSubmitted: (_) => _create(),
                  ),
                ),
                const SizedBox(width: 8),
                MButton(label: 'Create', size: MButtonSize.lg, expand: false, loading: _busy == 'new', onPressed: _busy == null ? _create : null),
              ],
            ),
            if (_error != null) ...[const SizedBox(height: 12), MErrorAlert(message: _error!)],
          ],
        );
      },
    );
  }
}
