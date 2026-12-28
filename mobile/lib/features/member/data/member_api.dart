import 'dart:convert';
import 'dart:io';

import 'package:archive/archive_io.dart';

import '../../../core/network/api_client.dart';
import '../../gallery/data/models/photo_model.dart';
import '../../gallery/domain/entities/photo_entity.dart';
import 'member_models.dart';

/// The member endpoints behind the redesign: favourites, albums, settings,
/// member uploads, forgot password, the face-photo check, event zips and
/// backup / restore (backend PR #150).
class MemberApi {
  MemberApi(this._api);

  final ApiClient _api;

  // ── Forgot password (#142), no session needed ───────────────────────────
  Future<void> requestPasswordCode(String email) =>
      _api.post('/user/auth/forgot-password', body: {'email': email});

  /// Swaps the e-mailed code for a short-lived reset token.
  Future<String> verifyPasswordCode(String email, String code) async {
    final json = await _api.post('/user/auth/forgot-password/verify', body: {'email': email, 'otp': code});
    return (json as Map<String, dynamic>)['reset_token'] as String;
  }

  Future<void> resetPassword(String resetToken, String newPassword) =>
      _api.post('/user/auth/reset-password', body: {'reset_token': resetToken, 'new_password': newPassword});

  /// Sets the member's display name (sign-up's Full Name, Edit profile).
  Future<void> updateName(String name) => _api.patch('/user/auth/me/profile', body: {'name': name});

  // ── Settings (#145) ─────────────────────────────────────────────────────
  Future<MemberPreferences> preferences() async =>
      MemberPreferences.fromJson(await _api.get('/user/auth/me/preferences') as Map<String, dynamic>);

  Future<MemberPreferences> updatePreferences(Map<String, bool> changes) async =>
      MemberPreferences.fromJson(await _api.patch('/user/auth/me/preferences', body: changes) as Map<String, dynamic>);

  // ── Favourites and albums (#144) ────────────────────────────────────────
  Future<({List<PhotoEntity> items, int total})> favorites({int limit = 100, int offset = 0}) async {
    final json = await _api.get('/user/favorites?limit=$limit&offset=$offset') as Map<String, dynamic>;
    return (items: _photos(json['items']), total: json['total'] as int? ?? 0);
  }

  Future<void> setFavorite(String photoId, bool favorite) =>
      _api.send(favorite ? 'PUT' : 'DELETE', '/user/favorites/$photoId');

  Future<List<MemberAlbum>> albums() async => [
    for (final a in (await _api.get('/user/albums') as List? ?? const [])) MemberAlbum.fromJson(a as Map<String, dynamic>),
  ];

  Future<MemberAlbum> createAlbum(String name) async =>
      MemberAlbum.fromJson(await _api.post('/user/albums', body: {'name': name}, requiresAuth: true) as Map<String, dynamic>);

  Future<MemberAlbum> renameAlbum(String id, String name) async =>
      MemberAlbum.fromJson(await _api.patch('/user/albums/$id', body: {'name': name}) as Map<String, dynamic>);

  Future<void> deleteAlbum(String id) => _api.delete('/user/albums/$id');

  Future<List<PhotoEntity>> albumPhotos(String id, {int limit = 100, int offset = 0}) async =>
      _photos(await _api.get('/user/albums/$id/photos?limit=$limit&offset=$offset'));

  Future<void> addToAlbum(String id, List<String> photoIds) =>
      _api.send('POST', '/user/albums/$id/photos', body: {'photo_ids': photoIds});

  Future<void> removeFromAlbum(String id, List<String> photoIds) =>
      _api.send('DELETE', '/user/albums/$id/photos', body: {'photo_ids': photoIds});

  /// The member is not on this photo: it leaves their photos (the others on
  /// it keep it) and is never given to them again.
  Future<void> reportNotMe(String photoId) =>
      _api.send('POST', '/user/photos/$photoId/not-me');

  // ── Group photo approvals (#146) ────────────────────────────────────────
  /// One photo: "approved" or "rejected". Returns the photo's new status.
  Future<String?> decide(String photoId, String decision) async {
    final json = await _api.post('/user/photos/$photoId/decision', body: {'decision': decision}, requiresAuth: true);
    return (json as Map<String, dynamic>?)?['photo_status'] as String?;
  }

  /// Photos waiting for the member's OK (Profile's "Pending Approvals").
  Future<int> pendingApprovalCount() async => (await _api.get('/user/photos/approvals?status=pending&limit=100') as List).length;

  /// "Approve all": every photo waiting for the member, or only [eventId]'s.
  Future<void> decideAll(String decision, {String? eventId, List<String>? photoIds}) => _api.send(
    'POST',
    '/user/photos/approvals/decision',
    body: {'decision': decision, 'event_id': ?eventId, 'photo_ids': ?photoIds},
  );

  // ── Member uploads (#147) ───────────────────────────────────────────────
  Future<MemberUpload> sendPhoto(String eventId, File file) async => MemberUpload.fromJson(
    await _api.postMultipart('/user/uploads', files: [file], fieldNames: ['file'], fields: {'event_id': eventId}, requiresAuth: true),
  );

  Future<List<MemberUpload>> myUploads({int limit = 50}) async {
    final json = await _api.get('/user/uploads?limit=$limit') as List;
    return [for (final u in json) MemberUpload.fromJson(u as Map<String, dynamic>)];
  }

  // ── Face photo check (#148) ─────────────────────────────────────────────
  Future<PhotoCheck> checkFacePhoto(File file) async {
    final json = await _api.postMultipart('/user/enroll/check', files: [file], fieldNames: ['file'], requiresAuth: true);
    return PhotoCheck(ok: json['ok'] as bool? ?? false, reason: json['reason'] as String?);
  }

  // ── Download all / backup ───────────────────────────────────────────────
  Future<File> downloadEvent(
    String eventId,
    File into, {
    void Function(int received, int? total)? onProgress,
    bool Function()? isCancelled,
  }) => _api.downloadToFile('/user/photos/event/$eventId/download', into, onProgress: onProgress, isCancelled: isCancelled);

  Future<File> downloadBackup(File into, {void Function(int received, int? total)? onProgress, bool Function()? isCancelled}) =>
      _api.downloadToFile('/user/backup', into, onProgress: onProgress, isCancelled: isCancelled);

  /// Reads only backup.json from a backup zip (the photos are still on the
  /// server, so nothing else is uploaded) and sends it.
  Future<RestoreResult> restore(File zip) async {
    final manifest = await readBackupManifest(zip);
    final json = await _api.post('/user/backup/restore', body: manifest, requiresAuth: true);
    return RestoreResult.fromJson(json as Map<String, dynamic>);
  }

  List<PhotoEntity> _photos(Object? items) => [
    for (final p in (items as List? ?? const [])) PhotoModel.fromJson(p as Map<String, dynamic>),
  ];
}

/// backup.json from a MultiAI backup zip. Only that entry is inflated, so a
/// multi-gigabyte backup is never read into memory.
Future<Map<String, dynamic>> readBackupManifest(File zip) async {
  final input = InputFileStream(zip.path);
  try {
    final archive = ZipDecoder().decodeStream(input);
    final entry = archive.findFile('backup.json');
    if (entry == null) throw const FormatException('This zip is not a MultiAI backup (no backup.json).');
    final data = entry.readBytes();
    if (data == null) throw const FormatException('backup.json could not be read.');
    final json = jsonDecode(utf8.decode(data));
    if (json is! Map<String, dynamic> || json['app'] != 'multai') {
      throw const FormatException('This file is not a MultiAI backup.');
    }
    return json;
  } finally {
    await input.close();
  }
}
