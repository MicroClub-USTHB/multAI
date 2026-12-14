import 'dart:io';
import 'package:flutter/material.dart';
import 'package:photo_view/photo_view.dart';
import 'package:photo_view/photo_view_gallery.dart';

import '../../../../di/injection_container.dart';
import '../../domain/entities/photo_image_size.dart';
import '../../domain/usecases/get_photo_image_usecase.dart';

class PhotoPreviewScreen extends StatefulWidget {
  final List<String> photoIds;

  /// Already-cached paths (the grid's thumbnails), shown while the medium
  /// copy loads.
  final Map<String, String> initialPaths;
  final int initialIndex;

  const PhotoPreviewScreen({
    super.key,
    required this.photoIds,
    required this.initialIndex,
    this.initialPaths = const {},
  });

  @override
  State<PhotoPreviewScreen> createState() => _PhotoPreviewScreenState();
}

class _PhotoPreviewScreenState extends State<PhotoPreviewScreen> {
  late final PageController _pageController;
  late int _currentIndex;
  final Map<String, String?> _mediumPaths = {};
  final Set<String> _loading = {};

  @override
  void initState() {
    super.initState();
    _currentIndex = widget.initialIndex;
    _pageController = PageController(initialPage: widget.initialIndex);
    _loadMedium(widget.photoIds[widget.initialIndex]);
  }

  @override
  void dispose() {
    _pageController.dispose();
    super.dispose();
  }

  /// The grid only keeps thumbnails; a full-screen view asks for the medium
  /// copy once per photo (the disk cache makes repeats free).
  Future<void> _loadMedium(String photoId) async {
    if (_mediumPaths.containsKey(photoId) || _loading.contains(photoId)) return;
    _loading.add(photoId);
    try {
      final result = await sl<GetPhotoImageUseCase>()(
        GetPhotoImageParams(photoId: photoId, size: PhotoImageSize.medium),
      );
      final path = result.fold((_) => null, (path) => path);
      if (!mounted || path == null) return;
      setState(() => _mediumPaths[photoId] = path);
    } finally {
      _loading.remove(photoId);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.black,
      body: Stack(
        children: [
          PhotoViewGallery.builder(
            pageController: _pageController,
            itemCount: widget.photoIds.length,
            onPageChanged: (index) {
              setState(() => _currentIndex = index);
              _loadMedium(widget.photoIds[index]);
            },
            builder: (context, index) {
              final photoId = widget.photoIds[index];
              final path = _mediumPaths[photoId] ?? widget.initialPaths[photoId];
              if (path == null) {
                return PhotoViewGalleryPageOptions.customChild(
                  child: GestureDetector(
                    onTap: () => _loadMedium(photoId),
                    child: const Center(
                      child: CircularProgressIndicator(color: Colors.white),
                    ),
                  ),
                  minScale: PhotoViewComputedScale.contained,
                  maxScale: PhotoViewComputedScale.covered * 3,
                );
              }
              return PhotoViewGalleryPageOptions(
                imageProvider: FileImage(File(path)),
                minScale: PhotoViewComputedScale.contained,
                maxScale: PhotoViewComputedScale.covered * 3,
                heroAttributes: PhotoViewHeroAttributes(tag: photoId),
              );
            },
            backgroundDecoration: const BoxDecoration(color: Colors.black),
            loadingBuilder: (context, event) => const Center(
              child: CircularProgressIndicator(color: Colors.white),
            ),
          ),
          Positioned(
            top: 40,
            left: 8,
            child: SafeArea(
              child: IconButton(
                icon: const Icon(Icons.close, color: Colors.white, size: 28),
                onPressed: () => Navigator.of(context).pop(),
              ),
            ),
          ),
          if (widget.photoIds.length > 1)
            Positioned(
              top: 40,
              left: 0,
              right: 0,
              child: SafeArea(
                child: Center(
                  child: Text(
                    '${_currentIndex + 1} / ${widget.photoIds.length}',
                    style: const TextStyle(
                      color: Colors.white,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ),
              ),
            ),
        ],
      ),
    );
  }
}
