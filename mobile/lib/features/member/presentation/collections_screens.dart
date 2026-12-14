import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:lucide_icons_flutter/lucide_icons.dart';

import '../../../core/constants/storage_keys.dart';
import '../../../core/design/components.dart';
import '../../../core/design/photo_thumb.dart';
import '../../../core/design/tokens.dart';
import '../../../core/router/app_routes.dart';
import '../../../core/storage/app_local_storage.dart';
import '../../../core/widgets/app_bottom_nav_bar.dart';
import '../../../di/injection_container.dart';
import '../../gallery/presentation/screens/gallery_screen.dart';
import '../data/member_api.dart';
import '../data/member_models.dart';

/// Figma ui / account page → Favorites: the photo list of the member's hearts.
class FavoritesScreen extends StatelessWidget {
  const FavoritesScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return PhotoListPage(
      title: 'Favorites',
      onBack: () => context.canPop() ? context.pop() : context.go(AppRoutes.gallery),
      dropUnfavorited: true,
      countLabel: (n, more) => '$n${more ? '+' : ''} favorite${n == 1 ? '' : 's'}',
      emptyTitle: 'No favorites yet',
      emptyDescription: 'Tap ••• on a photo and choose “Add to favorites”.',
      loader: (offset, limit) async => (await sl<MemberApi>().favorites(limit: limit, offset: offset)).items,
    );
  }
}

/// One album: its photos, with "Remove from album" in each photo's menu and
/// rename / delete in the header.
class AlbumScreen extends StatelessWidget {
  const AlbumScreen({super.key, required this.album});

  final MemberAlbum album;

  @override
  Widget build(BuildContext context) {
    return PhotoListPage(
      title: album.name,
      albumId: album.id,
      onBack: () => context.canPop() ? context.pop(true) : context.go(AppRoutes.albums),
      countLabel: (n, more) => '$n${more ? '+' : ''} photo${n == 1 ? '' : 's'}',
      emptyTitle: 'This album is empty',
      emptyDescription: 'Tap ••• on any photo and choose “Add to album”.',
      actions: (context) => [
        MRoundIconButton(
          icon: LucideIcons.pencil,
          label: 'Rename album',
          onTap: () async {
            final name = await _askName(context, title: 'Rename album', initial: album.name, action: 'Save');
            if (name == null || !context.mounted) return;
            try {
              await sl<MemberApi>().renameAlbum(album.id, name);
              if (context.mounted) context.pop(true);
            } catch (_) {
              if (context.mounted) showMToast(context, 'Couldn’t rename the album.', error: true);
            }
          },
        ),
        MRoundIconButton(
          icon: LucideIcons.trash2,
          label: 'Delete album',
          onTap: () => showMDialog<void>(
            context,
            icon: LucideIcons.trash2,
            tone: MDialogTone.destructive,
            title: 'Delete “${album.name}”?',
            description: 'The photos stay in your gallery; only the album goes.',
            actions: (ctx) => [
              MButton(label: 'Cancel', variant: MButtonVariant.secondary, size: MButtonSize.md, onPressed: () => Navigator.pop(ctx)),
              MButton(
                label: 'Delete',
                variant: MButtonVariant.destructive,
                size: MButtonSize.md,
                onPressed: () async {
                  Navigator.pop(ctx);
                  try {
                    await sl<MemberApi>().deleteAlbum(album.id);
                    if (context.mounted) context.pop(true);
                  } catch (_) {
                    if (context.mounted) showMToast(context, 'Couldn’t delete the album.', error: true);
                  }
                },
              ),
            ],
          ),
        ),
      ],
      loader: (offset, limit) => sl<MemberApi>().albumPhotos(album.id, limit: limit, offset: offset),
    );
  }
}

/// Figma ui / account page → My Albums: a grid of album covers (a 2×2 photo
/// mosaic), the count, and "New album".
class AlbumsScreen extends StatefulWidget {
  const AlbumsScreen({super.key, this.loader});

  /// Swapped in golden tests.
  final Future<List<MemberAlbum>> Function()? loader;

  @override
  State<AlbumsScreen> createState() => _AlbumsScreenState();
}

class _AlbumsScreenState extends State<AlbumsScreen> {
  late Future<List<MemberAlbum>> _albums = _load();

  Future<List<MemberAlbum>> _load() async {
    if (widget.loader != null) return widget.loader!();
    await migrateDeviceAlbums();
    return sl<MemberApi>().albums();
  }

  void _reload() => setState(() => _albums = _load());

  Future<void> _create() async {
    final name = await _askName(context, title: 'New album', action: 'Create');
    if (name == null || !mounted) return;
    try {
      await sl<MemberApi>().createAlbum(name);
      _reload();
    } catch (_) {
      if (mounted) showMToast(context, 'Couldn’t create the album.', error: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    final width = MediaQuery.sizeOf(context).width;
    final columns = width >= 900 ? 4 : width >= 600 ? 3 : 2;
    return Scaffold(
      backgroundColor: m.background,
      body: SafeArea(
        bottom: false,
        child: FutureBuilder<List<MemberAlbum>>(
          future: _albums,
          builder: (context, snap) {
            final albums = snap.data ?? const <MemberAlbum>[];
            return RefreshIndicator(
              onRefresh: () async => _reload(),
              color: m.primary,
              child: CustomScrollView(
                physics: const AlwaysScrollableScrollPhysics(),
                slivers: [
                  SliverToBoxAdapter(
                    child: MPageHeader(
                      title: 'My Albums',
                      onBack: () => context.canPop() ? context.pop() : context.go(AppRoutes.account),
                      subtitle: snap.hasData ? '${albums.length} album${albums.length == 1 ? '' : 's'}' : null,
                      actions: [MRoundIconButton(icon: LucideIcons.plus, label: 'New album', onTap: _create)],
                    ),
                  ),
                  if (snap.connectionState != ConnectionState.done)
                    SliverPadding(
                      padding: const EdgeInsets.symmetric(horizontal: 24),
                      sliver: SliverGrid.count(
                        crossAxisCount: columns,
                        crossAxisSpacing: 16,
                        mainAxisSpacing: 20,
                        childAspectRatio: .82,
                        children: [for (var i = 0; i < 4; i++) const MSkeleton()],
                      ),
                    )
                  else if (snap.hasError)
                    SliverPadding(
                      padding: const EdgeInsets.all(24),
                      sliver: SliverToBoxAdapter(child: MQueryError(message: 'Couldn’t load your albums.', onRetry: _reload)),
                    )
                  else if (albums.isEmpty)
                    SliverToBoxAdapter(
                      child: MEmptyState(
                        title: 'No albums yet',
                        description: 'Group your favourite moments by theme.',
                        action: MButton(label: 'New album', icon: LucideIcons.plus, size: MButtonSize.md, onPressed: _create),
                      ),
                    )
                  else
                    SliverPadding(
                      padding: const EdgeInsets.symmetric(horizontal: 24),
                      sliver: SliverGrid.builder(
                        gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(
                          crossAxisCount: columns,
                          crossAxisSpacing: 16,
                          mainAxisSpacing: 20,
                          childAspectRatio: .82,
                        ),
                        itemCount: albums.length,
                        itemBuilder: (context, i) => MRiseIn(
                          delay: Duration(milliseconds: 40 * i),
                          child: AlbumCard(
                            album: albums[i],
                            onTap: () async {
                              final changed = await context.push<bool>(AppRoutes.albumDetail, extra: albums[i]);
                              if (changed == true) _reload();
                            },
                          ),
                        ),
                      ),
                    ),
                  const SliverToBoxAdapter(child: SizedBox(height: AppBottomNavBar.reserved)),
                ],
              ),
            );
          },
        ),
      ),
    );
  }
}

/// Album cover: up to four photos in a rounded mosaic, the name and count.
class AlbumCard extends StatelessWidget {
  const AlbumCard({super.key, required this.album, required this.onTap});

  final MemberAlbum album;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    final ids = album.coverPhotoIds;
    Widget cell(int i) => i < ids.length ? PhotoThumb(photoId: ids[i], decodeWidth: 90) : ColoredBox(color: m.secondary);
    return Semantics(
      button: true,
      label: '${album.name}, ${album.photoCount} photos',
      child: GestureDetector(
        onTap: onTap,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Expanded(
              child: Container(
                padding: const EdgeInsets.all(4),
                decoration: BoxDecoration(
                  color: m.muted,
                  borderRadius: BorderRadius.circular(MRadius.xl),
                  border: Border.all(color: m.border),
                  boxShadow: MShadows.xs,
                ),
                child: ClipRRect(
                  borderRadius: BorderRadius.circular(MRadius.lg),
                  child: ids.isEmpty
                      ? Center(child: Icon(LucideIcons.images, size: 32, color: m.primary.withValues(alpha: .5)))
                      : ids.length < 4
                      ? cell(0)
                      : Column(
                          children: [
                            Expanded(child: Row(children: [Expanded(child: cell(0)), const SizedBox(width: 2), Expanded(child: cell(1))])),
                            const SizedBox(height: 2),
                            Expanded(child: Row(children: [Expanded(child: cell(2)), const SizedBox(width: 2), Expanded(child: cell(3))])),
                          ],
                        ),
                ),
              ),
            ),
            const SizedBox(height: 8),
            Text(album.name, style: MText.mdSemibold, maxLines: 1, overflow: TextOverflow.ellipsis),
            Text('${album.photoCount} photo${album.photoCount == 1 ? '' : 's'}', style: MText.xs.copyWith(color: m.mutedForeground)),
          ],
        ),
      ),
    );
  }
}

/// Albums used to live only on the phone (copies of the photo files, which
/// can't be matched back to server photos). Once per account, their names are
/// created on the server so they aren't lost; the local copies stay on disk.
Future<void> migrateDeviceAlbums() async {
  final storage = sl<AppLocalStorage>();
  final user = storage.getString(StorageKeys.currentUserId);
  final key = (user == null || user.isEmpty) ? 'user_albums' : 'user_albums_$user';
  final raw = storage.getString(key);
  if (raw == null || raw.isEmpty || storage.getString('${key}_migrated') == '1') return;
  try {
    final names = [for (final a in jsonDecode(raw) as List) (a as Map)['name'] as String];
    final existing = {for (final a in await sl<MemberApi>().albums()) a.name};
    for (final name in names.where((n) => !existing.contains(n))) {
      await sl<MemberApi>().createAlbum(name);
    }
    await storage.setString('${key}_migrated', '1');
  } catch (_) {
    // Try again next time.
  }
}

/// A name prompt in the Figma dialog.
Future<String?> _askName(BuildContext context, {required String title, String initial = '', required String action}) {
  final controller = TextEditingController(text: initial);
  return showMDialog<String>(
    context,
    title: title,
    body: MInput(
      hint: 'Album name',
      controller: controller,
      autofocus: true,
      textCapitalization: TextCapitalization.sentences,
      onSubmitted: (v) => v.trim().isEmpty ? null : Navigator.of(context, rootNavigator: true).pop(v.trim()),
    ),
    actions: (ctx) => [
      MButton(label: 'Cancel', variant: MButtonVariant.secondary, size: MButtonSize.md, onPressed: () => Navigator.pop(ctx)),
      MButton(
        label: action,
        size: MButtonSize.md,
        onPressed: () {
          final v = controller.text.trim();
          if (v.isNotEmpty) Navigator.pop(ctx, v);
        },
      ),
    ],
  ).whenComplete(controller.dispose);
}
