import 'dart:io';

import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:lucide_icons_flutter/lucide_icons.dart';
import 'package:path_provider/path_provider.dart';
import 'package:share_plus/share_plus.dart';

import '../../../core/design/components.dart';
import '../../../core/design/tokens.dart';
import '../../../core/errors/failure.dart';
import '../../../core/network/api_client.dart';
import '../../../di/injection_container.dart';
import '../data/member_api.dart';
import '../data/member_models.dart';

/// Figma ui / account page, "Backup your pictures": Backup → progress →
/// Done. The zip (every photo, one folder per event, plus backup.json with
/// favourites, albums and settings) is kept on the phone through the share
/// sheet ("Save to Files", Drive…). Below, restore from a backup zip: only
/// backup.json is read, the photos are still on the server.
Future<void> showBackupSheet(BuildContext context) =>
    showMSheet<void>(context, title: 'Backup', builder: (_) => const BackupPanel());

enum _Stage { idle, saving, done }

class BackupPanel extends StatefulWidget {
  const BackupPanel({super.key});

  @override
  State<BackupPanel> createState() => _BackupPanelState();
}

class _BackupPanelState extends State<BackupPanel> with SingleTickerProviderStateMixin {
  _Stage _stage = _Stage.idle;
  double? _progress;
  int _count = 0;
  bool _cancelled = false;
  bool _restoring = false;
  RestoreResult? _restored;
  String? _error;
  late final AnimationController _bounce = AnimationController(vsync: this, duration: const Duration(milliseconds: 900));

  @override
  void dispose() {
    _cancelled = true;
    _bounce.dispose();
    super.dispose();
  }

  String get _fileName {
    final d = DateTime.now();
    String two(int n) => n.toString().padLeft(2, '0');
    return 'MultiAI-backup-${d.year}-${two(d.month)}-${two(d.day)}.zip';
  }

  Future<void> _backup() async {
    setState(() => (_stage = _Stage.saving, _progress = null, _error = null, _cancelled = false));
    _bounce.repeat(reverse: true);
    try {
      final dir = await getTemporaryDirectory();
      final file = await sl<MemberApi>().downloadBackup(
        File('${dir.path}/$_fileName'),
        onProgress: (got, total) {
          if (total != null && total > 0 && mounted) setState(() => _progress = got / total);
        },
        isCancelled: () => _cancelled,
      );
      final manifest = await readBackupManifest(file);
      _count = (manifest['photo_ids'] as List?)?.length ?? 0;
      if (!mounted) return;
      final box = context.findRenderObject() as RenderBox?;
      await Share.shareXFiles(
        [XFile(file.path, mimeType: 'application/zip')],
        subject: 'MultiAI backup',
        sharePositionOrigin: box == null ? null : box.localToGlobal(Offset.zero) & box.size,
      );
      if (mounted) setState(() => _stage = _Stage.done);
    } on DownloadCancelled {
      // Sheet closed.
    } catch (e) {
      if (mounted) {
        setState(() {
          _stage = _Stage.idle;
          _error = e is RateLimitFailure ? 'You just made a backup. Try again in a few minutes.' : 'Couldn’t make the backup. Try again.';
        });
      }
    } finally {
      _bounce.stop();
    }
  }

  Future<void> _restore() async {
    final picked = await FilePicker.pickFiles(type: FileType.custom, allowedExtensions: const ['zip']);
    final path = picked?.files.single.path;
    if (path == null || !mounted) return;
    setState(() => (_restoring = true, _restored = null, _error = null));
    try {
      final result = await sl<MemberApi>().restore(File(path));
      if (mounted) setState(() => _restored = result);
    } on FormatException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } catch (_) {
      if (mounted) setState(() => _error = 'Couldn’t restore this backup.');
    } finally {
      if (mounted) setState(() => _restoring = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    final percent = _progress == null ? null : (_progress! * 100).round();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Container(
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 24),
          decoration: BoxDecoration(color: m.muted, borderRadius: BorderRadius.circular(MRadius.lg)),
          child: Column(
            children: [
              AnimatedBuilder(
                animation: _bounce,
                builder: (context, child) => Transform.translate(offset: Offset(0, -6 * Curves.easeOut.transform(_bounce.value)), child: child),
                child: Container(
                  width: 52,
                  height: 52,
                  decoration: BoxDecoration(
                    color: m.background,
                    borderRadius: BorderRadius.circular(MRadius.lg),
                    border: Border.all(color: m.border),
                    boxShadow: MShadows.xs,
                  ),
                  child: Icon(LucideIcons.cloudUpload, size: 28, color: _stage == _Stage.saving ? m.primary : m.mutedForeground),
                ),
              ),
              const SizedBox(height: 20),
              Text('Backup your pictures', style: MText.hXsBold.copyWith(color: m.primary)),
              const SizedBox(height: 8),
              ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 320),
                child: Text(
                  'Save every photo you’re in as one zip on this device. Keep it: it also brings back your favorites and albums.',
                  textAlign: TextAlign.center,
                  style: MText.sm.copyWith(color: m.mutedForeground),
                ),
              ),
            ],
          ),
        ),
        const SizedBox(height: 16),
        AnimatedSwitcher(
          duration: const Duration(milliseconds: 250),
          child: switch (_stage) {
            _Stage.done => MButton(
              key: const ValueKey('done'),
              label: 'Done · $_count photo${_count == 1 ? '' : 's'} saved',
              icon: LucideIcons.circleCheck,
              onPressed: () => Navigator.of(context).pop(),
            ),
            _Stage.saving => Semantics(
              key: const ValueKey('saving'),
              label: 'Backing up',
              value: percent == null ? null : '$percent%',
              child: ClipRRect(
                borderRadius: BorderRadius.circular(MRadius.lg),
                child: SizedBox(
                  height: 44,
                  child: Stack(
                    fit: StackFit.expand,
                    children: [
                      LinearProgressIndicator(value: _progress, backgroundColor: m.secondary, color: m.primary),
                      Center(
                        child: Text(
                          percent == null ? 'Preparing your zip…' : '$percent%',
                          style: MText.smMedium.copyWith(color: (_progress ?? 0) > .5 ? m.primaryForeground : m.primary),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ),
            _Stage.idle => MButton(key: const ValueKey('idle'), label: 'Backup', variant: MButtonVariant.secondary, onPressed: _backup),
          },
        ),
        Padding(
          padding: const EdgeInsets.symmetric(vertical: 20),
          child: Row(
            children: [
              Expanded(child: Divider(color: m.border, height: 1)),
              Padding(
                padding: const EdgeInsets.symmetric(horizontal: 10),
                child: Text('Already have a backup?', style: MText.xs.copyWith(fontWeight: FontWeight.w600, color: m.mutedForeground)),
              ),
              Expanded(child: Divider(color: m.border, height: 1)),
            ],
          ),
        ),
        MButton(
          label: 'Restore from a backup',
          icon: LucideIcons.folderOpen,
          variant: MButtonVariant.outline,
          loading: _restoring,
          onPressed: _restoring || _stage == _Stage.saving ? null : _restore,
        ),
        if (_restored != null) ...[
          const SizedBox(height: 12),
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Padding(padding: const EdgeInsets.only(top: 2), child: Icon(LucideIcons.circleCheck, size: 16, color: m.success)),
              const SizedBox(width: 8),
              Expanded(child: Text(_restoredText(_restored!), style: MText.sm.copyWith(color: m.success))),
            ],
          ),
        ],
        if (_error != null) ...[const SizedBox(height: 12), MErrorAlert(message: _error!)],
      ],
    );
  }

  String _restoredText(RestoreResult r) {
    final b = StringBuffer(
      'Restored ${r.favorites} favorite${r.favorites == 1 ? '' : 's'}, '
      '${r.albums} new album${r.albums == 1 ? '' : 's'} (${r.albumPhotos} photos)',
    );
    if (r.preferences) b.write(' and your settings');
    b.write('.');
    if (r.skippedPhotos > 0) b.write(' ${r.skippedPhotos} photos you can no longer see were skipped.');
    return b.toString();
  }
}
