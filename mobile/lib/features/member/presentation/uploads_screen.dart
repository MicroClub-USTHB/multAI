import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:go_router/go_router.dart';
import 'package:image_picker/image_picker.dart';
import 'package:lucide_icons_flutter/lucide_icons.dart';

import '../../../core/design/components.dart';
import '../../../core/design/photo_thumb.dart';
import '../../../core/design/tokens.dart';
import '../../../core/errors/failure.dart';
import '../../../core/router/app_routes.dart';
import '../../../core/widgets/app_bottom_nav_bar.dart';
import '../../../di/injection_container.dart';
import '../../events/domain/entities/event_entity.dart';
import '../../events/presentation/bloc/events_bloc.dart';
import '../../notifications/presentation/screens/notifications_screen.dart' show timeAgo;
import '../data/member_api.dart';
import '../data/member_models.dart';

/// Member uploads (issue #147): send photos to an event you joined; the team
/// reviews them and approved ones go through face matching like any event
/// photo. The list shows each upload's status.
class UploadsScreen extends StatefulWidget {
  const UploadsScreen({super.key, this.loader});

  /// Swapped in golden tests.
  final Future<List<MemberUpload>> Function()? loader;

  @override
  State<UploadsScreen> createState() => _UploadsScreenState();
}

class _UploadsScreenState extends State<UploadsScreen> {
  late Future<List<MemberUpload>> _uploads = _load();

  /// Files being sent now, with their state.
  final _sending = <_Sending>[];

  Future<List<MemberUpload>> _load() => widget.loader?.call() ?? sl<MemberApi>().myUploads();

  Future<void> _send() async {
    final events = context.read<EventsBloc>().state;
    final open = events is EventsLoaded ? events.activeEvents.where((e) => !e.isArchived).toList() : <EventEntity>[];
    if (open.isEmpty) {
      showMToast(context, 'Join an event first: photos go to an event you joined.', error: true);
      return;
    }
    final event = open.length == 1
        ? open.first
        : await showMSheet<EventEntity>(
            context,
            title: 'Send photos to…',
            description: 'The team checks them before they’re added.',
            builder: (ctx) => Column(
              children: [
                for (final e in open)
                  ListTile(
                    contentPadding: const EdgeInsets.symmetric(horizontal: 4),
                    leading: Container(
                      width: 40,
                      height: 40,
                      decoration: BoxDecoration(
                        color: parseHexColor(e.logoColor)?.withValues(alpha: .15) ?? ctx.m.secondary,
                        borderRadius: BorderRadius.circular(MRadius.lg),
                      ),
                      alignment: Alignment.center,
                      child: e.logoUrl != null
                          ? EventLogo(logoUrl: e.logoUrl!, height: 24, maxWidth: 32)
                          : Icon(LucideIcons.partyPopper, size: 18, color: ctx.m.primary),
                    ),
                    title: Text(e.name, style: MText.mdMedium),
                    trailing: Icon(LucideIcons.chevronRight, size: 18, color: ctx.m.mutedForeground),
                    onTap: () => Navigator.pop(ctx, e),
                  ),
              ],
            ),
          );
    if (event == null || !mounted) return;
    final files = await ImagePicker().pickMultiImage(maxWidth: 4096, maxHeight: 4096, imageQuality: 92, limit: 30);
    if (files.isEmpty || !mounted) return;
    final batch = [for (final f in files) _Sending(File(f.path), event.name)];
    setState(() => _sending.insertAll(0, batch));
    for (final item in batch) {
      try {
        await sl<MemberApi>().sendPhoto(event.id, item.file);
        item.state = _SendState.sent;
      } on RateLimitFailure {
        item.state = _SendState.failed;
        item.error = 'Limit reached: 30 photos an hour.';
      } catch (_) {
        item.state = _SendState.failed;
        item.error = 'Couldn’t send it.';
      }
      if (mounted) setState(() {});
    }
    final sent = batch.where((b) => b.state == _SendState.sent).length;
    if (!mounted) return;
    showMToast(context, sent == batch.length ? 'Sent. The team will review ${sent == 1 ? 'it' : 'them'}.' : '$sent of ${batch.length} sent.', error: sent < batch.length);
    setState(() {
      _sending.removeWhere((s) => s.state == _SendState.sent);
      _uploads = _load();
    });
  }

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    return Scaffold(
      backgroundColor: m.background,
      body: SafeArea(
        bottom: false,
        child: FutureBuilder<List<MemberUpload>>(
          future: _uploads,
          builder: (context, snap) {
            final uploads = snap.data ?? const <MemberUpload>[];
            return RefreshIndicator(
              onRefresh: () async => setState(() => _uploads = _load()),
              color: m.primary,
              child: CustomScrollView(
                physics: const AlwaysScrollableScrollPhysics(),
                slivers: [
                  SliverToBoxAdapter(
                    child: MPageHeader(
                      title: 'My uploads',
                      subtitle: 'Photos you took at an event. The team reviews them before they’re added.',
                      onBack: () => context.canPop() ? context.pop() : context.go(AppRoutes.account),
                    ),
                  ),
                  SliverPadding(
                    padding: const EdgeInsets.fromLTRB(24, 0, 24, 20),
                    sliver: SliverToBoxAdapter(child: MButton(label: 'Send photos', icon: LucideIcons.imageUp, onPressed: _send)),
                  ),
                  if (_sending.isNotEmpty)
                    SliverPadding(
                      padding: const EdgeInsets.fromLTRB(24, 0, 24, 12),
                      sliver: SliverList.separated(
                        itemCount: _sending.length,
                        separatorBuilder: (_, _) => const SizedBox(height: 8),
                        itemBuilder: (context, i) => _SendingRow(item: _sending[i]),
                      ),
                    ),
                  if (snap.connectionState != ConnectionState.done)
                    SliverPadding(
                      padding: const EdgeInsets.symmetric(horizontal: 24),
                      sliver: SliverList.separated(
                        itemCount: 3,
                        separatorBuilder: (_, _) => const SizedBox(height: 8),
                        itemBuilder: (_, _) => const MSkeleton(height: 64),
                      ),
                    )
                  else if (snap.hasError)
                    SliverPadding(
                      padding: const EdgeInsets.symmetric(horizontal: 24),
                      sliver: SliverToBoxAdapter(
                        child: MQueryError(message: 'Couldn’t load your uploads.', onRetry: () => setState(() => _uploads = _load())),
                      ),
                    )
                  else if (uploads.isEmpty && _sending.isEmpty)
                    const SliverToBoxAdapter(
                      child: MEmptyState(title: 'No uploads yet', description: 'Share the shots you took so everyone in them gets them.'),
                    )
                  else
                    SliverPadding(
                      padding: const EdgeInsets.symmetric(horizontal: 24),
                      sliver: SliverList.separated(
                        itemCount: uploads.length,
                        separatorBuilder: (_, _) => const SizedBox(height: 8),
                        itemBuilder: (context, i) => MRiseIn(delay: Duration(milliseconds: 30 * i.clamp(0, 10)), child: _UploadRow(upload: uploads[i])),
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

enum _SendState { sending, sent, failed }

class _Sending {
  _Sending(this.file, this.eventName);

  final File file;
  final String eventName;
  _SendState state = _SendState.sending;
  String? error;
}

class _SendingRow extends StatelessWidget {
  const _SendingRow({required this.item});

  final _Sending item;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    return MCard(
      padding: const EdgeInsets.all(10),
      child: Row(
        children: [
          ClipRRect(
            borderRadius: BorderRadius.circular(MRadius.md),
            child: Image.file(item.file, width: 44, height: 44, fit: BoxFit.cover, cacheWidth: 120),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(item.eventName, style: MText.smMedium, maxLines: 1, overflow: TextOverflow.ellipsis),
                Text(
                  item.state == _SendState.failed ? item.error ?? 'Failed' : 'Sending…',
                  style: MText.xs.copyWith(color: item.state == _SendState.failed ? m.destructive : m.mutedForeground),
                ),
              ],
            ),
          ),
          if (item.state == _SendState.sending)
            const SizedBox.square(dimension: 18, child: CircularProgressIndicator(strokeWidth: 2))
          else
            Icon(item.state == _SendState.failed ? LucideIcons.circleAlert : LucideIcons.circleCheck, size: 18, color: item.state == _SendState.failed ? m.destructive : m.success),
        ],
      ),
    );
  }
}

class _UploadRow extends StatelessWidget {
  const _UploadRow({required this.upload});

  final MemberUpload upload;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    final (label, color, icon) = switch (upload.status) {
      MemberUploadStatus.pending => ('Waiting for review', m.accentForeground, LucideIcons.clock),
      MemberUploadStatus.approved => ('Added', m.success, LucideIcons.circleCheck),
      MemberUploadStatus.rejected => ('Not added', m.destructive, LucideIcons.circleX),
    };
    return MCard(
      padding: const EdgeInsets.all(10),
      child: Row(
        children: [
          SizedBox.square(
            dimension: 44,
            child: upload.photoId != null
                ? PhotoThumb(photoId: upload.photoId, radius: MRadius.md, decodeWidth: 44)
                : DecoratedBox(
                    decoration: BoxDecoration(color: m.secondary, borderRadius: BorderRadius.circular(MRadius.md)),
                    child: Icon(LucideIcons.image, size: 18, color: m.primary),
                  ),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(upload.eventName ?? upload.filename, style: MText.smMedium, maxLines: 1, overflow: TextOverflow.ellipsis),
                Text(
                  upload.status == MemberUploadStatus.rejected && upload.rejectionReason != null
                      ? upload.rejectionReason!
                      : '${upload.filename} · ${timeAgo(upload.createdAt)}',
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: MText.xs.copyWith(color: m.mutedForeground),
                ),
              ],
            ),
          ),
          const SizedBox(width: 8),
          MBadge(label: label, color: color, icon: icon),
        ],
      ),
    );
  }
}
