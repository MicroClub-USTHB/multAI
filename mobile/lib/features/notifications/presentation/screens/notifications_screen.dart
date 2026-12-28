import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:go_router/go_router.dart';
import 'package:lucide_icons_flutter/lucide_icons.dart';

import '../../../../core/design/components.dart';
import '../../../../core/design/mascot.dart';
import '../../../../core/design/photo_thumb.dart';
import '../../../../core/design/tokens.dart';
import '../../../../core/router/app_routes.dart';
import '../../../../core/widgets/app_bottom_nav_bar.dart';
import '../../../../di/injection_container.dart';
import '../../../member/data/member_api.dart';
import '../../domain/entities/notification_entity.dart';
import '../bloc/notifications_bloc.dart';

enum NotificationsTab { unread, approvals, uploads, all }

/// Figma ui / notification: back chevron and "Notifications", the Unread /
/// Approvals / Uploads / All tabs, then one card per notification (event
/// logo, title, time, unread dot, text). Approval cards carry "View details"
/// and "Approve"; the Approvals tab has "Approve all".
class NotificationsScreen extends StatefulWidget {
  const NotificationsScreen({super.key});

  @override
  State<NotificationsScreen> createState() => _NotificationsScreenState();
}

class _NotificationsScreenState extends State<NotificationsScreen> {
  final _approving = <String>{};
  bool _approvingAll = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) context.read<NotificationBloc>().add(LoadNotifications());
    });
  }

  void _markRead(List<String> ids) {
    if (ids.isNotEmpty) context.read<NotificationBloc>().add(MarkNotificationRead(notificationIds: ids));
  }

  void _open(NotificationEntity n) {
    if (!n.isRead) _markRead([n.id]);
    if (n.isApproval) {
      context.push(n.photoId == null ? AppRoutes.photoApproval : '${AppRoutes.photoApproval}?photoId=${n.photoId}');
    } else if (n.isUpload) {
      context.push(AppRoutes.uploads);
    } else if (n.rawType == 'event_invite') {
      context.go(AppRoutes.events);
    } else if (n.photoId != null || n.rawType == 'face_match' || n.rawType == 'photo_distributed') {
      context.go(AppRoutes.gallery);
    }
  }

  Future<void> _approve(NotificationEntity n) async {
    final id = n.photoId;
    if (id == null) return;
    setState(() => _approving.add(n.id));
    try {
      await sl<MemberApi>().decide(id, 'approved');
      if (!mounted) return;
      _markRead([n.id]);
      showMToast(context, 'Photo approved');
    } catch (_) {
      if (mounted) showMToast(context, 'Couldn’t approve the photo.', error: true);
    } finally {
      if (mounted) setState(() => _approving.remove(n.id));
    }
  }

  Future<void> _approveAll(List<NotificationEntity> approvals) async {
    setState(() => _approvingAll = true);
    try {
      await sl<MemberApi>().decideAll('approved');
      if (!mounted) return;
      _markRead([for (final n in approvals) if (!n.isRead) n.id]);
      showMToast(context, 'All waiting photos approved');
    } catch (_) {
      if (mounted) showMToast(context, 'Couldn’t approve them all.', error: true);
    } finally {
      if (mounted) setState(() => _approvingAll = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return BlocBuilder<NotificationBloc, NotificationState>(
      builder: (context, state) {
        final items = switch (state) {
          NotificationLoaded s => s.notifications,
          NotificationOffline s => s.cachedNotifications,
          _ => const <NotificationEntity>[],
        };
        return NotificationsView(
          items: items,
          loading: state is NotificationInitial || state is NotificationLoading,
          error: state is NotificationError ? state.errorPresentation.description : null,
          approving: _approving,
          approvingAll: _approvingAll,
          onRetry: () => context.read<NotificationBloc>().add(LoadNotifications()),
          onRefresh: () async => context.read<NotificationBloc>().add(LoadNotifications()),
          onBack: () => context.canPop() ? context.pop() : context.go(AppRoutes.home),
          onOpen: _open,
          onApprove: _approve,
          onApproveAll: _approveAll,
          onMarkAllRead: () => context.read<NotificationBloc>().add(MarkAllNotificationsRead()),
        );
      },
    );
  }
}

/// The Notifications layout without blocs (golden tests render it).
class NotificationsView extends StatefulWidget {
  const NotificationsView({
    super.key,
    required this.items,
    this.loading = false,
    this.error,
    this.approving = const {},
    this.approvingAll = false,
    required this.onRetry,
    required this.onRefresh,
    required this.onBack,
    required this.onOpen,
    required this.onApprove,
    required this.onApproveAll,
    required this.onMarkAllRead,
    this.now,
  });

  final List<NotificationEntity> items;
  final bool loading;
  final String? error;
  final Set<String> approving;
  final bool approvingAll;
  final VoidCallback onRetry;
  final Future<void> Function() onRefresh;
  final VoidCallback onBack;
  final ValueChanged<NotificationEntity> onOpen;
  final ValueChanged<NotificationEntity> onApprove;
  final ValueChanged<List<NotificationEntity>> onApproveAll;
  final VoidCallback onMarkAllRead;

  /// Fixed clock for golden tests.
  final DateTime? now;

  @override
  State<NotificationsView> createState() => _NotificationsViewState();
}

class _NotificationsViewState extends State<NotificationsView> {
  NotificationsTab _tab = NotificationsTab.unread;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    final items = widget.items;
    final unread = items.where((n) => !n.isRead).toList();
    final approvals = items.where((n) => n.isApproval).toList();
    final uploads = items.where((n) => n.isUpload).toList();
    final shown = switch (_tab) {
      NotificationsTab.unread => unread,
      NotificationsTab.approvals => approvals,
      NotificationsTab.uploads => uploads,
      NotificationsTab.all => items,
    };
    final waiting = approvals.where((n) => !n.isRead).toList();

    return Scaffold(
      backgroundColor: m.background,
      body: SafeArea(
        bottom: false,
        child: RefreshIndicator(
          onRefresh: widget.onRefresh,
          color: m.primary,
          child: CustomScrollView(
            physics: const AlwaysScrollableScrollPhysics(),
            slivers: [
              SliverToBoxAdapter(
                child: MPageHeader(
                  title: 'Notifications',
                  onBack: widget.onBack,
                  actions: [
                    if (unread.isNotEmpty)
                      MRoundIconButton(icon: LucideIcons.checkCheck, label: 'Mark all read', onTap: widget.onMarkAllRead),
                  ],
                ),
              ),
              SliverPadding(
                padding: const EdgeInsets.fromLTRB(24, 0, 24, 20),
                sliver: SliverToBoxAdapter(
                  child: MTabs<NotificationsTab>(
                    value: _tab,
                    scrollable: true,
                    onChanged: (t) => setState(() => _tab = t),
                    options: [
                      (NotificationsTab.unread, 'Unread (${unread.length})'),
                      (NotificationsTab.approvals, 'Approvals (${approvals.length})'),
                      (NotificationsTab.uploads, 'Uploads (${uploads.length})'),
                      (NotificationsTab.all, 'All (${items.length})'),
                    ],
                  ),
                ),
              ),
              if (_tab == NotificationsTab.approvals && waiting.isNotEmpty)
                SliverPadding(
                  padding: const EdgeInsets.fromLTRB(24, 0, 24, 12),
                  sliver: SliverToBoxAdapter(
                    child: MCard(
                      color: m.accent,
                      padding: const EdgeInsets.fromLTRB(14, 10, 10, 10),
                      child: Row(
                        children: [
                          Icon(LucideIcons.shieldCheck, size: 20, color: m.accentForeground),
                          const SizedBox(width: 10),
                          Expanded(
                            child: Text(
                              '${waiting.length} photo${waiting.length == 1 ? '' : 's'} waiting for you',
                              style: MText.smMedium.copyWith(color: m.accentForeground),
                            ),
                          ),
                          MButton(
                            label: 'Approve all',
                            size: MButtonSize.sm,
                            loading: widget.approvingAll,
                            onPressed: () => widget.onApproveAll(waiting),
                          ),
                        ],
                      ),
                    ),
                  ),
                ),
              if (widget.loading && items.isEmpty)
                SliverPadding(
                  padding: const EdgeInsets.symmetric(horizontal: 24),
                  sliver: SliverList.separated(
                    itemCount: 4,
                    separatorBuilder: (_, _) => const SizedBox(height: 10),
                    itemBuilder: (_, _) => const MSkeleton(height: 76),
                  ),
                )
              else if (widget.error != null && items.isEmpty)
                SliverPadding(
                  padding: const EdgeInsets.symmetric(horizontal: 24),
                  sliver: SliverToBoxAdapter(child: MQueryError(message: widget.error!, onRetry: widget.onRetry)),
                )
              else if (shown.isEmpty)
                SliverToBoxAdapter(
                  child: MEmptyState(
                    title: switch (_tab) {
                      NotificationsTab.unread => 'You’re all caught up',
                      NotificationsTab.approvals => 'No photos waiting for your approval',
                      NotificationsTab.uploads => 'No news about your uploads',
                      NotificationsTab.all => 'No notifications to show here',
                    },
                    mood: _tab == NotificationsTab.unread ? MascotMood.idle : MascotMood.sad,
                  ),
                )
              else
                SliverPadding(
                  padding: const EdgeInsets.symmetric(horizontal: 24),
                  sliver: SliverList.separated(
                    itemCount: shown.length,
                    separatorBuilder: (_, _) => const SizedBox(height: 10),
                    itemBuilder: (context, i) => MRiseIn(
                      key: ValueKey('${_tab.name}-${shown[i].id}'),
                      delay: Duration(milliseconds: 30 * i.clamp(0, 10)),
                      child: NotificationCard(
                        notification: shown[i],
                        now: widget.now,
                        approving: widget.approving.contains(shown[i].id),
                        onOpen: () => widget.onOpen(shown[i]),
                        onApprove: () => widget.onApprove(shown[i]),
                      ),
                    ),
                  ),
                ),
              const SliverToBoxAdapter(child: SizedBox(height: AppBottomNavBar.reserved)),
            ],
          ),
        ),
      ),
    );
  }
}

/// Figma notification card: event logo (or a type icon), title, time, unread
/// dot, then "Event: text"; approvals get "View details" and "Approve".
class NotificationCard extends StatelessWidget {
  const NotificationCard({
    super.key,
    required this.notification,
    required this.onOpen,
    required this.onApprove,
    this.approving = false,
    this.now,
  });

  final NotificationEntity notification;
  final VoidCallback onOpen;
  final VoidCallback onApprove;
  final bool approving;
  final DateTime? now;

  (IconData, String, String) get _look {
    final n = notification;
    if (n.isApproval) {
      return (LucideIcons.shieldCheck, 'Photo approval', 'You appear in a new photo. Choose who can see it.');
    }
    switch (n.rawType) {
      case 'personal_upload_added':
        return (LucideIcons.imageUp, 'Your photo was added', 'A photo you sent is now in the event.');
      case 'personal_upload_rejected':
        return (LucideIcons.imageOff, 'Your photo wasn’t added', 'The team didn’t add a photo you sent.');
      case 'face_match':
      case 'photo_distributed':
        return (LucideIcons.images, 'You’re in a new photo', 'We recognised you in a new photo. It is in your gallery.');
      case 'group_photo_approved':
        return (LucideIcons.circleCheck, 'Group photo published', 'Everyone approved the group photo.');
      case 'group_photo_removed':
        return (LucideIcons.trash2, 'Group photo removed', 'Someone in the photo said no, so it was removed.');
      case 'event_invite':
        return (LucideIcons.calendarDays, 'Event invite', 'You have been invited to an event.');
    }
    return (LucideIcons.info, 'Notification', '');
  }

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    final n = notification;
    final (icon, defTitle, defBody) = _look;
    final title = (n.payload['title'] as String?) ?? defTitle;
    final body = n.body.isNotEmpty ? n.body : defBody;
    final tint = parseHexColor(n.eventLogoColor);
    return MCard(
      onTap: onOpen,
      padding: const EdgeInsets.all(10),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            width: 30,
            height: 30,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              color: n.eventLogoUrl != null ? Colors.white : (tint ?? m.foreground),
              border: n.eventLogoUrl != null ? Border.all(color: tint ?? m.border, width: 1.5) : null,
            ),
            clipBehavior: Clip.antiAlias,
            alignment: Alignment.center,
            child: n.eventLogoUrl != null
                ? Padding(padding: const EdgeInsets.all(4), child: EventLogo(logoUrl: n.eventLogoUrl!, height: 18, maxWidth: 22))
                : Icon(icon, size: 16, color: m.isDark ? m.background : Colors.white),
          ),
          const SizedBox(width: 10),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Expanded(child: Text(title, style: MText.sm.copyWith(fontWeight: n.isRead ? FontWeight.w400 : FontWeight.w600))),
                    const SizedBox(width: 8),
                    Text(timeAgo(n.createdAt, now), style: MText.xs.copyWith(color: m.mutedForeground, height: 20 / 12)),
                    if (!n.isRead) ...[
                      const SizedBox(width: 6),
                      Padding(
                        padding: const EdgeInsets.only(top: 6),
                        child: Container(width: 8, height: 8, decoration: BoxDecoration(color: m.primary, shape: BoxShape.circle)),
                      ),
                    ],
                  ],
                ),
                if (body.isNotEmpty) ...[
                  const SizedBox(height: 2),
                  Text.rich(
                    TextSpan(
                      children: [
                        if (n.eventName != null) TextSpan(text: '${n.eventName}: ', style: TextStyle(color: m.primary)),
                        TextSpan(text: body),
                      ],
                    ),
                    style: MText.xs.copyWith(color: m.mutedForeground),
                  ),
                ],
                if (n.isApproval) ...[
                  const SizedBox(height: 10),
                  Row(
                    mainAxisAlignment: MainAxisAlignment.end,
                    children: [
                      MButton(label: 'View details', size: MButtonSize.sm, onPressed: onOpen),
                      if (n.photoId != null && !n.isRead) ...[
                        const SizedBox(width: 6),
                        MButton(label: 'Approve', size: MButtonSize.sm, variant: MButtonVariant.secondary, loading: approving, onPressed: onApprove),
                      ],
                    ],
                  ),
                ],
              ],
            ),
          ),
        ],
      ),
    );
  }
}

/// "Just now", "5 min. ago", "3 hr. ago", "Yesterday", "4 days ago", then "29 Nov".
String timeAgo(DateTime at, [DateTime? now]) {
  final d = (now ?? DateTime.now()).difference(at);
  if (d.inSeconds < 60) return 'Just now';
  if (d.inMinutes < 60) return '${d.inMinutes} min. ago';
  if (d.inHours < 24) return '${d.inHours} hr. ago';
  if (d.inDays == 1) return 'Yesterday';
  if (d.inDays < 7) return '${d.inDays} days ago';
  const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  return '${at.day} ${months[at.month - 1]}';
}
