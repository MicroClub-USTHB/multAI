import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:go_router/go_router.dart';
import 'package:lucide_icons_flutter/lucide_icons.dart';
import 'package:screen_protector/screen_protector.dart';

import '../../../../core/design/components.dart';
import '../../../../core/design/photo_thumb.dart';
import '../../../../core/design/tokens.dart';
import '../../../../core/router/app_routes.dart';
import '../../../../di/injection_container.dart';
import '../../../gallery/domain/entities/photo_entity.dart';
import '../../../gallery/presentation/widgets/member_photos.dart';
import '../../../member/data/member_api.dart';
import '../../../notifications/presentation/screens/notifications_screen.dart' show timeAgo;
import '../../domain/entities/photo_approval_entity.dart';
import '../bloc/photo_approval_bloc.dart';
import 'widgets/removal_request_sheet.dart';

/// Photo approvals: group photos the member appears in that wait for their
/// OK (Request removal / Accept, or Approve all), then the recent decisions. The
/// photos can't be screenshotted here.
class PhotoApprovalPage extends StatefulWidget {
  const PhotoApprovalPage({super.key, this.focusPhotoId});

  /// Opened from a notification: this photo comes first and is highlighted.
  final String? focusPhotoId;

  @override
  State<PhotoApprovalPage> createState() => _PhotoApprovalPageState();
}

class _PhotoApprovalPageState extends State<PhotoApprovalPage> {
  String? _deciding;
  bool _approvingAll = false;

  @override
  void initState() {
    super.initState();
    ScreenProtector.preventScreenshotOn();
    ScreenProtector.protectDataLeakageOn();
  }

  @override
  void dispose() {
    ScreenProtector.preventScreenshotOff();
    ScreenProtector.protectDataLeakageOff();
    super.dispose();
  }

  Future<void> _approveAll() async {
    setState(() => _approvingAll = true);
    try {
      await sl<MemberApi>().decideAll('approved');
      if (!mounted) return;
      showMToast(context, 'All waiting photos approved');
      context.read<PhotoApprovalBloc>().add(LoadApprovals());
    } catch (_) {
      if (mounted) showMToast(context, 'Couldn’t approve them all.', error: true);
    } finally {
      if (mounted) setState(() => _approvingAll = false);
    }
  }

  Future<void> _requestRemoval(PhotoApprovalEntity a) async {
    final bloc = context.read<PhotoApprovalBloc>();
    final removal = await showRemovalRequestSheet(context);
    if (removal == null || !mounted) return;
    setState(() => _deciding = a.photoId);
    bloc.add(RejectPhoto(photoId: a.photoId, removal: removal));
  }

  @override
  Widget build(BuildContext context) {
    return BlocConsumer<PhotoApprovalBloc, PhotoApprovalState>(
      listener: (context, state) {
        if (state is PhotoApprovalDecisionSuccess) {
          setState(() => _deciding = null);
          showMToast(
            context,
            state.photoStatus == 'not_me'
                ? 'Removed from your photos. The others in it keep it.'
                : state.decision == 'approved'
                ? switch (state.photoStatus) {
                    'approved' => 'Everyone agreed: the photo is published.',
                    'in_review' => 'Accepted. Someone else asked to remove it, so the team will decide.',
                    _ => 'Accepted. Waiting for the others in it.',
                  }
                : 'Request sent. The photo is hidden while the team reviews it.',
          );
        }
        if (state is PhotoApprovalError) {
          setState(() => _deciding = null);
          showMToast(context, state.errorPresentation.description, error: true);
        }
      },
      builder: (context, state) {
        if (state is PhotoApprovalInitial) context.read<PhotoApprovalBloc>().add(LoadApprovals());
        final loaded = state is PhotoApprovalLoaded ? state : null;
        return ApprovalsView(
          pending: loaded?.pending,
          history: loaded?.history ?? const [],
          error: state is PhotoApprovalError && loaded == null ? state.errorPresentation.description : null,
          focusPhotoId: widget.focusPhotoId,
          deciding: _deciding,
          approvingAll: _approvingAll,
          onBack: () => context.canPop() ? context.pop() : context.go(AppRoutes.home),
          onRefresh: () async => context.read<PhotoApprovalBloc>().add(LoadApprovals()),
          onAccept: (a) {
            setState(() => _deciding = a.photoId);
            context.read<PhotoApprovalBloc>().add(ApprovePhoto(photoId: a.photoId));
          },
          onReject: _requestRemoval,
          onApproveAll: _approveAll,
        );
      },
    );
  }
}

/// The approvals layout without blocs (golden tests render it).
class ApprovalsView extends StatelessWidget {
  const ApprovalsView({
    super.key,
    required this.pending,
    required this.history,
    this.error,
    this.focusPhotoId,
    this.deciding,
    this.approvingAll = false,
    required this.onBack,
    required this.onRefresh,
    required this.onAccept,
    required this.onReject,
    required this.onApproveAll,
  });

  /// Null while loading.
  final List<PhotoApprovalEntity>? pending;
  final List<PhotoApprovalEntity> history;
  final String? error;
  final String? focusPhotoId;
  final String? deciding;
  final bool approvingAll;
  final VoidCallback onBack;
  final Future<void> Function() onRefresh;
  final ValueChanged<PhotoApprovalEntity> onAccept;
  final ValueChanged<PhotoApprovalEntity> onReject;
  final VoidCallback onApproveAll;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    final items = [...?pending]..sort((a, b) => (b.photoId == focusPhotoId ? 1 : 0) - (a.photoId == focusPhotoId ? 1 : 0));
    final width = MediaQuery.sizeOf(context).width;
    final columns = width >= 1100 ? 3 : width >= 700 ? 2 : 1;
    // Both labels need about 170 px each: one above the other on narrow phones.
    final stacked = width < 420;
    final decided = history.where((h) => !h.decision.isPending).take(10).toList();
    return Scaffold(
      backgroundColor: m.background,
      body: SafeArea(
        child: RefreshIndicator(
          onRefresh: onRefresh,
          color: m.primary,
          child: CustomScrollView(
            physics: const AlwaysScrollableScrollPhysics(),
            slivers: [
              SliverToBoxAdapter(
                child: MPageHeader(
                  title: 'Photo approvals',
                  onBack: onBack,
                  subtitle: pending == null
                      ? null
                      : items.isEmpty
                      ? 'Nothing waiting for you'
                      : '${items.length} photo${items.length == 1 ? '' : 's'} waiting for you',
                ),
              ),
              SliverPadding(
                padding: const EdgeInsets.symmetric(horizontal: 24),
                sliver: SliverToBoxAdapter(
                  child: Container(
                    padding: const EdgeInsets.all(14),
                    decoration: BoxDecoration(
                      color: m.muted,
                      borderRadius: BorderRadius.circular(MRadius.xl),
                      border: Border.all(color: m.border),
                    ),
                    child: Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Padding(padding: const EdgeInsets.only(top: 2), child: Icon(LucideIcons.info, size: 16, color: m.primary)),
                        const SizedBox(width: 12),
                        Expanded(
                          child: Text(
                            'Everyone in a photo must accept before it goes public. If anyone asks to remove it, it stays hidden and the team decides whether to publish or remove it.',
                            style: MText.sm.copyWith(fontSize: 13, color: m.mutedForeground, height: 1.6),
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
              ),
              if (items.length > 1)
                SliverPadding(
                  padding: const EdgeInsets.fromLTRB(24, 16, 24, 0),
                  sliver: SliverToBoxAdapter(
                    child: Align(
                      alignment: Alignment.centerRight,
                      child: MButton(
                        label: 'Approve all (${items.length})',
                        icon: LucideIcons.checkCheck,
                        size: MButtonSize.md,
                        loading: approvingAll,
                        onPressed: onApproveAll,
                      ),
                    ),
                  ),
                ),
              const SliverToBoxAdapter(child: SizedBox(height: 20)),
              if (pending == null && error == null)
                const SliverPadding(
                  padding: EdgeInsets.symmetric(horizontal: 24),
                  sliver: SliverToBoxAdapter(child: AspectRatio(aspectRatio: 4 / 5, child: MSkeleton(radius: MRadius.xxl))),
                )
              else if (error != null)
                SliverPadding(
                  padding: const EdgeInsets.symmetric(horizontal: 24),
                  sliver: SliverToBoxAdapter(child: MQueryError(message: error!, onRetry: () => onRefresh())),
                )
              else if (items.isEmpty)
                const SliverToBoxAdapter(
                  child: MEmptyState(
                    title: 'All caught up',
                    description: 'No photos are waiting for your approval. We’ll notify you when there’s one.',
                  ),
                )
              else
                SliverPadding(
                  padding: const EdgeInsets.symmetric(horizontal: 24),
                  sliver: SliverGrid.builder(
                    gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(
                      crossAxisCount: columns,
                      crossAxisSpacing: 16,
                      mainAxisSpacing: 16,
                      mainAxisExtent: (width - 48 - 16 * (columns - 1)) / columns * 3 / 4 + (stacked ? 216 : 168),
                    ),
                    itemCount: items.length,
                    itemBuilder: (context, i) => MRiseIn(
                      delay: Duration(milliseconds: 50 * i),
                      child: _ApprovalCard(
                        approval: items[i],
                        highlight: items[i].photoId == focusPhotoId,
                        stacked: stacked,
                        busy: deciding == items[i].photoId,
                        onAccept: () => onAccept(items[i]),
                        onReject: () => onReject(items[i]),
                      ),
                    ),
                  ),
                ),
              if (decided.isNotEmpty) ...[
                SliverPadding(
                  padding: const EdgeInsets.fromLTRB(24, 32, 24, 12),
                  sliver: SliverToBoxAdapter(
                    child: Row(
                      children: [
                        Icon(LucideIcons.history, size: 14, color: m.mutedForeground),
                        const SizedBox(width: 8),
                        Text('RECENT DECISIONS', style: MText.xs.copyWith(fontWeight: FontWeight.w600, letterSpacing: 1.2, color: m.mutedForeground)),
                      ],
                    ),
                  ),
                ),
                SliverPadding(
                  padding: const EdgeInsets.symmetric(horizontal: 24),
                  sliver: SliverToBoxAdapter(
                    child: Container(
                      decoration: BoxDecoration(
                        color: m.card,
                        border: Border.all(color: m.border),
                        borderRadius: BorderRadius.circular(MRadius.xl),
                      ),
                      clipBehavior: Clip.antiAlias,
                      child: Column(
                        children: [
                          for (var i = 0; i < decided.length; i++) ...[
                            if (i > 0) Divider(height: 1, color: m.border),
                            _DecisionRow(approval: decided[i]),
                          ],
                        ],
                      ),
                    ),
                  ),
                ),
              ],
              const SliverToBoxAdapter(child: SizedBox(height: 32)),
            ],
          ),
        ),
      ),
    );
  }
}

class _ApprovalCard extends StatelessWidget {
  const _ApprovalCard({required this.approval, required this.highlight, required this.stacked, required this.busy, required this.onAccept, required this.onReject});

  final PhotoApprovalEntity approval;
  final bool highlight;
  final bool stacked;
  final bool busy;
  final VoidCallback onAccept;
  final VoidCallback onReject;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    final remove = MButton(
      label: 'Request removal',
      size: MButtonSize.md,
      variant: MButtonVariant.destructive,
      expand: true,
      onPressed: busy ? null : onReject,
    );
    final accept = MButton(
      label: 'Accept',
      icon: LucideIcons.check,
      size: MButtonSize.md,
      expand: true,
      loading: busy,
      onPressed: busy ? null : onAccept,
    );
    return AnimatedContainer(
      duration: const Duration(milliseconds: 300),
      decoration: BoxDecoration(
        color: m.card,
        borderRadius: BorderRadius.circular(MRadius.xxl),
        border: Border.all(color: highlight ? m.primary.withValues(alpha: .4) : m.border),
        boxShadow: highlight ? [BoxShadow(color: m.ring, spreadRadius: 3)] : null,
      ),
      clipBehavior: Clip.antiAlias,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Expanded(
            child: GestureDetector(
              onTap: () => openPhotoViewer(context, [_asPhoto(approval)], 0),
              child: Hero(tag: approval.photoId, child: PhotoThumb(photoId: approval.photoId, decodeWidth: 400)),
            ),
          ),
          Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Text('PHOTO APPROVAL', style: MText.xs.copyWith(fontSize: 11, fontWeight: FontWeight.w600, letterSpacing: 1.2, color: m.primary)),
                const SizedBox(height: 4),
                Text('You appear in this photo', style: MText.mdSemibold),
                const SizedBox(height: 2),
                Text('Can the others in it see it too?', style: MText.sm.copyWith(color: m.mutedForeground)),
                const SizedBox(height: 16),
                if (stacked) ...[accept, const SizedBox(height: 8), remove] else
                  Row(
                    children: [
                      Expanded(child: remove),
                      const SizedBox(width: 8),
                      Expanded(child: accept),
                    ],
                  ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _DecisionRow extends StatelessWidget {
  const _DecisionRow({required this.approval});

  final PhotoApprovalEntity approval;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    final ok = approval.decision.isApproved;
    return InkWell(
      onTap: () => openPhotoViewer(context, [_asPhoto(approval)], 0),
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Row(
          children: [
            SizedBox.square(dimension: 44, child: PhotoThumb(photoId: approval.photoId, radius: MRadius.md, decodeWidth: 44)),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(ok ? 'You accepted' : 'You asked to remove it', style: MText.smMedium),
                  if (approval.decidedAt != null) Text(timeAgo(approval.decidedAt!), style: MText.xs.copyWith(color: m.mutedForeground)),
                ],
              ),
            ),
            MBadge(label: approval.decision.label, color: ok ? m.success : m.destructive, icon: ok ? LucideIcons.check : LucideIcons.x),
          ],
        ),
      ),
    );
  }
}

/// The viewer works on photos; an approval only knows its photo id.
PhotoEntity _asPhoto(PhotoApprovalEntity a) => PhotoEntity(
  id: a.photoId,
  eventId: '',
  visibility: PhotoVisibility.private,
  status: PhotoStatus.pending,
  createdAt: a.decidedAt ?? DateTime.now(),
);
