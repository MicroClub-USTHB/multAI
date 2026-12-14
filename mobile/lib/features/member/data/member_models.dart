/// Data the redesign reads from the member endpoints added for issues
/// #142–#148 (backend PR #150).
library;

class MemberPreferences {
  const MemberPreferences({
    this.autoApproveGroupPhotos = false,
    this.notifyAll = true,
    this.notifyNewPictures = true,
    this.notifyFullyApproved = true,
    this.notifyNeedsApproval = true,
  });

  final bool autoApproveGroupPhotos;
  final bool notifyAll;
  final bool notifyNewPictures;
  final bool notifyFullyApproved;
  final bool notifyNeedsApproval;

  factory MemberPreferences.fromJson(Map<String, dynamic> json) => MemberPreferences(
    autoApproveGroupPhotos: json['auto_approve_group_photos'] as bool? ?? false,
    notifyAll: json['notify_all'] as bool? ?? true,
    notifyNewPictures: json['notify_new_pictures'] as bool? ?? true,
    notifyFullyApproved: json['notify_fully_approved'] as bool? ?? true,
    notifyNeedsApproval: json['notify_needs_approval'] as bool? ?? true,
  );

  Map<String, dynamic> toJson() => {
    'auto_approve_group_photos': autoApproveGroupPhotos,
    'notify_all': notifyAll,
    'notify_new_pictures': notifyNewPictures,
    'notify_fully_approved': notifyFullyApproved,
    'notify_needs_approval': notifyNeedsApproval,
  };

  MemberPreferences copyWith({
    bool? autoApproveGroupPhotos,
    bool? notifyAll,
    bool? notifyNewPictures,
    bool? notifyFullyApproved,
    bool? notifyNeedsApproval,
  }) => MemberPreferences(
    autoApproveGroupPhotos: autoApproveGroupPhotos ?? this.autoApproveGroupPhotos,
    notifyAll: notifyAll ?? this.notifyAll,
    notifyNewPictures: notifyNewPictures ?? this.notifyNewPictures,
    notifyFullyApproved: notifyFullyApproved ?? this.notifyFullyApproved,
    notifyNeedsApproval: notifyNeedsApproval ?? this.notifyNeedsApproval,
  );
}

class MemberAlbum {
  const MemberAlbum({
    required this.id,
    required this.name,
    required this.createdAt,
    this.photoCount = 0,
    this.coverPhotoIds = const [],
  });

  final String id;
  final String name;
  final DateTime createdAt;
  final int photoCount;
  final List<String> coverPhotoIds;

  factory MemberAlbum.fromJson(Map<String, dynamic> json) => MemberAlbum(
    id: json['id'] as String,
    name: json['name'] as String,
    createdAt: DateTime.tryParse(json['created_at'] as String? ?? '') ?? DateTime.now(),
    photoCount: json['photo_count'] as int? ?? 0,
    coverPhotoIds: [for (final p in (json['cover_photo_ids'] as List? ?? const [])) p as String],
  );
}

enum MemberUploadStatus { pending, approved, rejected }

class MemberUpload {
  const MemberUpload({
    required this.id,
    required this.eventId,
    this.eventName,
    required this.filename,
    required this.status,
    this.rejectionReason,
    this.photoId,
    required this.createdAt,
  });

  final String id;
  final String eventId;
  final String? eventName;
  final String filename;
  final MemberUploadStatus status;
  final String? rejectionReason;
  final String? photoId;
  final DateTime createdAt;

  factory MemberUpload.fromJson(Map<String, dynamic> json) => MemberUpload(
    id: json['id'] as String,
    eventId: json['event_id'] as String,
    eventName: json['event_name'] as String?,
    filename: json['filename'] as String? ?? 'photo',
    status: switch (json['status']) {
      'approved' => MemberUploadStatus.approved,
      'rejected' => MemberUploadStatus.rejected,
      _ => MemberUploadStatus.pending,
    },
    rejectionReason: json['rejection_reason'] as String?,
    photoId: json['photo_id'] as String?,
    createdAt: DateTime.tryParse(json['created_at'] as String? ?? '') ?? DateTime.now(),
  );
}

/// Result of POST /user/enroll/check: [reason] is no_face, multiple_faces,
/// face_too_small, too_dark or blurry.
class PhotoCheck {
  const PhotoCheck({required this.ok, this.reason});

  final bool ok;
  final String? reason;

  String get message => switch (reason) {
    'no_face' => 'We couldn’t find a face. Face the camera in good light.',
    'multiple_faces' => 'More than one face is in the photo. Take it alone.',
    'face_too_small' => 'Your face is too small. Move closer to the camera.',
    'too_dark' => 'The photo is too dark. Find more light.',
    'blurry' => 'The photo is blurry. Hold still and try again.',
    _ => 'This photo can’t be used. Try another one.',
  };
}

class RestoreResult {
  const RestoreResult({this.favorites = 0, this.albums = 0, this.albumPhotos = 0, this.skippedPhotos = 0, this.preferences = false});

  final int favorites;
  final int albums;
  final int albumPhotos;
  final int skippedPhotos;
  final bool preferences;

  factory RestoreResult.fromJson(Map<String, dynamic> json) => RestoreResult(
    favorites: json['favorites'] as int? ?? 0,
    albums: json['albums'] as int? ?? 0,
    albumPhotos: json['album_photos'] as int? ?? 0,
    skippedPhotos: json['skipped_photos'] as int? ?? 0,
    preferences: json['preferences'] as bool? ?? false,
  );
}
