import 'dart:io';

import 'package:flutter/material.dart';

import '../../di/injection_container.dart';
import '../../features/gallery/domain/entities/photo_image_size.dart';
import '../../features/gallery/domain/usecases/get_photo_image_usecase.dart';
import '../constants/end_points.dart';
import 'tokens.dart';

/// Resolves a photo to a cached file path.
typedef PhotoPathLoader = Future<String?> Function(String photoId, PhotoImageSize size);

/// A member photo from the API, cached on disk by the gallery repository.
/// Fades in when ready; a lavender gradient stands in meanwhile.
class PhotoThumb extends StatefulWidget {
  const PhotoThumb({
    super.key,
    required this.photoId,
    this.size = PhotoImageSize.thumb,
    this.fit = BoxFit.cover,
    this.radius = 0,
    this.decodeWidth,
  });

  final String? photoId;
  final PhotoImageSize size;
  final BoxFit fit;
  final double radius;

  /// Decode width in logical pixels (the grid cell), to save memory.
  final double? decodeWidth;

  /// Swapped in tests to serve local files.
  static PhotoPathLoader loader = _defaultLoader;
  static final _paths = <String, String>{};

  /// Evict unresized gallery images and forget their local paths.
  /// Resized thumbnails have separate cache keys and are left to Flutter.
  static Future<void> clearCache() async {
    final providers = <FileImage>{
      for (final path in _paths.values) FileImage(File(path)),
    };
    _paths.clear();
    await Future.wait(providers.map((provider) => provider.evict()));
  }

  static Future<String?> _defaultLoader(String id, PhotoImageSize size) async {
    final result = await sl<GetPhotoImageUseCase>()(GetPhotoImageParams(photoId: id, size: size));
    return result.fold((_) => null, (path) => path);
  }

  /// The file path for [id] (memoised, so scrolling back is instant).
  static Future<String?> resolve(String id, [PhotoImageSize size = PhotoImageSize.thumb]) async {
    final key = '$id/${size.name}';
    final known = _paths[key];
    if (known != null) return known;
    final path = await loader(id, size);
    if (path != null) _paths[key] = path;
    return path;
  }

  @override
  State<PhotoThumb> createState() => _PhotoThumbState();
}

class _PhotoThumbState extends State<PhotoThumb> {
  Future<String?>? _path;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void didUpdateWidget(covariant PhotoThumb oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.photoId != widget.photoId || oldWidget.size != widget.size) _load();
  }

  void _load() => _path = widget.photoId == null ? null : PhotoThumb.resolve(widget.photoId!, widget.size);

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    final placeholder = DecoratedBox(
      decoration: BoxDecoration(
        gradient: LinearGradient(begin: Alignment.topLeft, end: Alignment.bottomRight, colors: [m.secondary, m.ring]),
      ),
    );
    final dpr = MediaQuery.devicePixelRatioOf(context);
    return ClipRRect(
      borderRadius: BorderRadius.circular(widget.radius),
      child: FutureBuilder<String?>(
        future: _path,
        builder: (context, snap) {
          final path = snap.data;
          if (path == null) return SizedBox.expand(child: placeholder);
          return Stack(
            fit: StackFit.expand,
            children: [
              placeholder,
              Image.file(
                File(path),
                fit: widget.fit,
                cacheWidth: widget.decodeWidth == null ? null : (widget.decodeWidth! * dpr).round(),
                gaplessPlayback: true,
                frameBuilder: (context, child, frame, sync) => sync
                    ? child
                    : AnimatedOpacity(
                        opacity: frame == null ? 0 : 1,
                        duration: const Duration(milliseconds: 300),
                        curve: Curves.easeOut,
                        child: child,
                      ),
                errorBuilder: (_, _, _) => placeholder,
              ),
            ],
          );
        },
      ),
    );
  }
}

/// The event logo (served publicly at `logoUrl` on the API host).
class EventLogo extends StatelessWidget {
  const EventLogo({super.key, required this.logoUrl, this.height = 26, this.maxWidth = 60});

  final String logoUrl;
  final double height;
  final double maxWidth;

  @override
  Widget build(BuildContext context) {
    final url = logoUrl.startsWith('http') ? logoUrl : '${EndPoints.baseUrl}$logoUrl';
    return ConstrainedBox(
      constraints: BoxConstraints(maxHeight: height, maxWidth: maxWidth),
      child: Image.network(
        url,
        height: height,
        fit: BoxFit.contain,
        errorBuilder: (_, _, _) => const SizedBox.shrink(),
      ),
    );
  }
}

/// A logo colour ("#E4572E") as a [Color]; null if it isn't a plain hex.
Color? parseHexColor(String? value) {
  if (value == null || !RegExp(r'^#[0-9a-fA-F]{6}$').hasMatch(value)) return null;
  return Color(int.parse('FF${value.substring(1)}', radix: 16));
}
