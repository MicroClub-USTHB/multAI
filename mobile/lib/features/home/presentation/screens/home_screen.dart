import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:flutter_svg/flutter_svg.dart';
import 'package:go_router/go_router.dart';
import 'package:lucide_icons_flutter/lucide_icons.dart';

import '../../../../core/design/components.dart';
import '../../../../core/design/mascot.dart';
import '../../../../core/design/tokens.dart';
import '../../../../core/extensions/string_extensions.dart';
import '../../../../core/router/app_routes.dart';
import '../../../../core/widgets/app_bottom_nav_bar.dart';
import '../../../../di/injection_container.dart';
import '../../../events/presentation/bloc/events_bloc.dart';
import '../../../member/data/member_api.dart';
import '../../../events/presentation/screens/qr_scan_screen.dart';
import '../../../notifications/presentation/bloc/notifications_bloc.dart';

/// Figma ui / home page: "MultiAi" and the bell, a large excited mascot, and
/// the Join Event card over its lower half. Joined events live on the Events
/// tab.
class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  final _code = TextEditingController();
  int _pending = 0;
  final _focus = FocusNode();
  String? _fieldError;
  bool _fromQr = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      final events = context.read<EventsBloc>().state;
      if (events is EventsInitial || events is EventsFailure) context.read<EventsBloc>().add(GetUserEventsRequested());
      if (context.read<NotificationBloc>().state is! NotificationLoaded) {
        context.read<NotificationBloc>().add(LoadNotifications());
      }
    });
    _loadPending();
  }

  Future<void> _loadPending() async {
    try {
      final n = await sl<MemberApi>().pendingApprovalCount();
      if (mounted) setState(() => _pending = n);
    } catch (_) {}
  }

  @override
  void dispose() {
    _code.dispose();
    _focus.dispose();
    super.dispose();
  }

  void _join(String raw, {required bool qr}) {
    final code = raw.toEventCode();
    if (code.isEmpty) {
      setState(() => _fieldError = 'Paste the event link or code.');
      return;
    }
    FocusScope.of(context).unfocus();
    setState(() {
      _fieldError = null;
      _fromQr = qr;
    });
    context.read<EventsBloc>().add(JoinEventRequested(eventCode: code));
  }

  Future<void> _scan() async {
    final value = await Navigator.of(context).push<String>(MaterialPageRoute(builder: (_) => const QrScanScreen()));
    if (value == null || value.isEmpty || !mounted) return;
    _join(value, qr: true);
  }

  void _invalid() {
    showMDialog<void>(
      context,
      icon: LucideIcons.circleAlert,
      tone: MDialogTone.destructive,
      title: _fromQr ? 'Invalid QR Code' : 'Invalid URL',
      description: 'We couldn’t find the event linked to your ${_fromQr ? 'QR code' : 'URL'}. Please try again.',
      actions: (ctx) => [
        MButton(label: 'Cancel', variant: MButtonVariant.secondary, size: MButtonSize.md, onPressed: () => Navigator.pop(ctx)),
        MButton(
          label: 'Try again',
          size: MButtonSize.md,
          onPressed: () {
            Navigator.pop(ctx);
            if (_fromQr) {
              _scan();
            } else {
              _focus.requestFocus();
              _code.selection = TextSelection(baseOffset: 0, extentOffset: _code.text.length);
            }
          },
        ),
      ],
    );
  }

  @override
  Widget build(BuildContext context) {
    return BlocConsumer<EventsBloc, EventsState>(
      listenWhen: (a, b) => b is JoinEventSuccess || b is JoinEventFailure,
      listener: (context, state) {
        if (state is JoinEventSuccess) {
          _code.clear();
          showMToast(context, 'You joined the event');
          context.go(AppRoutes.events);
        } else if (state is JoinEventFailure) {
          if (state.notFound) {
            _invalid();
          } else {
            showMToast(context, state.errorPresentation.description, error: true);
          }
        }
      },
      builder: (context, state) => BlocBuilder<NotificationBloc, NotificationState>(
        builder: (context, n) => HomeView(
          code: _code,
          focus: _focus,
          fieldError: _fieldError,
          joining: state is JoinEventLoading,
          unread: n is NotificationLoaded ? n.unreadCount : 0,
          pendingApprovals: _pending,
          onApprovals: () async {
            await context.push(AppRoutes.photoApproval);
            _loadPending();
          },
          onJoin: () => _join(_code.text, qr: false),
          onScan: _scan,
          onBell: () => context.push(AppRoutes.notifications),
          onChanged: () => _fieldError == null ? null : setState(() => _fieldError = null),
        ),
      ),
    );
  }
}

/// Home layout without blocs (golden tests render it).
class HomeView extends StatelessWidget {
  const HomeView({
    super.key,
    required this.code,
    this.focus,
    this.fieldError,
    this.joining = false,
    this.unread = 0,
    this.pendingApprovals = 0,
    this.onApprovals,
    required this.onJoin,
    required this.onScan,
    required this.onBell,
    this.onChanged,
  });

  final TextEditingController code;
  final FocusNode? focus;
  final String? fieldError;
  final bool joining;
  final int unread;
  final int pendingApprovals;
  final VoidCallback? onApprovals;
  final VoidCallback onJoin;
  final VoidCallback onScan;
  final VoidCallback onBell;
  final VoidCallback? onChanged;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    return Scaffold(
      backgroundColor: m.muted,
      body: DecoratedBox(
        decoration: BoxDecoration(
          gradient: LinearGradient(begin: Alignment.topCenter, end: Alignment.bottomCenter, colors: [m.secondary, m.muted]),
        ),
        child: SafeArea(
          bottom: false,
          child: SingleChildScrollView(
            keyboardDismissBehavior: ScrollViewKeyboardDismissBehavior.onDrag,
            padding: const EdgeInsets.fromLTRB(24, 24, 24, AppBottomNavBar.reserved + 16),
            child: Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 420),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Row(
                      children: [
                        Expanded(child: Text('MultiAi', style: MText.hXsSemibold.copyWith(height: 20 / 24))),
                        MRoundIconButton(icon: LucideIcons.bell, label: 'Notifications', onTap: onBell, badge: unread),
                      ],
                    ),
                    if (pendingApprovals > 0) ...[
                      const SizedBox(height: 16),
                      MRiseIn(child: _ApprovalsBanner(count: pendingApprovals, onTap: onApprovals)),
                    ],
                    const SizedBox(height: 24),
                    const _ExcitedMascot(),
                    // The card overlaps the mascot's lower half (Figma).
                    Transform.translate(
                      offset: const Offset(0, -2),
                      child: MRiseIn(
                        child: _JoinCard(
                          code: code,
                          focus: focus,
                          fieldError: fieldError,
                          joining: joining,
                          onJoin: onJoin,
                          onScan: onScan,
                          onChanged: onChanged,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

/// "1 photo needs your OK": group photos waiting for the member.
class _ApprovalsBanner extends StatelessWidget {
  const _ApprovalsBanner({required this.count, this.onTap});

  final int count;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    return Material(
      color: m.card.withValues(alpha: .7),
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(MRadius.lg), side: BorderSide(color: m.border)),
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
          child: Row(
            children: [
              Container(
                width: 36,
                height: 36,
                decoration: BoxDecoration(color: m.secondary, shape: BoxShape.circle),
                child: Icon(LucideIcons.shieldCheck, size: 18, color: m.primary),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text('$count photo${count == 1 ? ' needs' : 's need'} your OK', style: MText.smSemibold),
                    Text('You appear in them. Choose if they go public.', style: MText.xs.copyWith(color: m.mutedForeground)),
                  ],
                ),
              ),
              Icon(LucideIcons.chevronRight, size: 18, color: m.mutedForeground),
            ],
          ),
        ),
      ),
    );
  }
}

/// The mascot at 201 × 205 with its two "excited" marks (Figma 36:4683/4) that
/// pop in turn; only its top 138 px sit above the card.
class _ExcitedMascot extends StatefulWidget {
  const _ExcitedMascot();

  @override
  State<_ExcitedMascot> createState() => _ExcitedMascotState();
}

class _ExcitedMascotState extends State<_ExcitedMascot> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(vsync: this, duration: const Duration(milliseconds: 2400))..repeat();

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  double _pop(double t, double start) {
    final x = ((t - start) % 1 + 1) % 1;
    if (x > .25) return 1;
    return 1 + .25 * math.sin(x / .25 * math.pi);
  }

  @override
  Widget build(BuildContext context) {
    final reduce = MediaQuery.maybeDisableAnimationsOf(context) ?? false;
    return SizedBox(
      height: 138,
      child: Center(
        child: SizedBox(
          width: 201,
          height: 138,
          child: Stack(
            clipBehavior: Clip.none,
            children: [
              const Positioned(left: 0, top: 0, width: 201, height: 205, child: Mascot(height: 205)),
              AnimatedBuilder(
                animation: _c,
                builder: (context, _) {
                  final t = reduce ? .5 : _c.value;
                  return Stack(
                    clipBehavior: Clip.none,
                    children: [
                      Positioned(
                        left: 100.5 + 81,
                        top: -8,
                        child: Transform.rotate(
                          angle: -8 * math.pi / 180,
                          child: Transform.scale(scale: _pop(t, 0), child: SvgPicture.asset('assets/figma/mark-1.svg', width: 16.9, height: 25.4)),
                        ),
                      ),
                      Positioned(
                        left: 100.5 + 99,
                        top: 9,
                        child: Transform.rotate(
                          angle: 35.6 * math.pi / 180,
                          child: Transform.scale(scale: _pop(t, .05), child: SvgPicture.asset('assets/figma/mark-2.svg', width: 17.7, height: 25.4)),
                        ),
                      ),
                    ],
                  );
                },
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// Figma "Join Event" card: a URL box and a "Scan QR code" box split by "Or".
class _JoinCard extends StatelessWidget {
  const _JoinCard({
    required this.code,
    this.focus,
    this.fieldError,
    required this.joining,
    required this.onJoin,
    required this.onScan,
    this.onChanged,
  });

  final TextEditingController code;
  final FocusNode? focus;
  final String? fieldError;
  final bool joining;
  final VoidCallback onJoin;
  final VoidCallback onScan;
  final VoidCallback? onChanged;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    final box = BoxDecoration(
      color: m.muted,
      borderRadius: BorderRadius.circular(MRadius.lg),
      border: Border.all(color: m.border),
    );
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 30),
      decoration: BoxDecoration(color: m.card, borderRadius: BorderRadius.circular(MRadius.xxl), boxShadow: MShadows.sm),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text('Join Event', textAlign: TextAlign.center, style: MText.hMdSemibold.copyWith(color: m.primary)),
          const SizedBox(height: 8),
          Text(
            'Enter an event link or scan a QR code',
            textAlign: TextAlign.center,
            style: MText.mdMedium.copyWith(color: m.mutedForeground),
          ),
          const SizedBox(height: 28),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 20),
            decoration: box,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                const _OptionHeading(icon: LucideIcons.link, title: 'Join with a URL', subtitle: 'Paste the event link below'),
                const SizedBox(height: 20),
                MInput(
                  hint: 'Enter a url',
                  controller: code,
                  focusNode: focus,
                  error: fieldError,
                  keyboardType: TextInputType.url,
                  textInputAction: TextInputAction.go,
                  onChanged: (_) => onChanged?.call(),
                  onSubmitted: (_) => onJoin(),
                ),
                const SizedBox(height: 20),
                MButton(label: 'Join Event', loading: joining, onPressed: onJoin),
              ],
            ),
          ),
          Padding(
            padding: const EdgeInsets.symmetric(vertical: 12),
            child: Row(
              children: [
                Expanded(child: Divider(color: m.border, height: 1)),
                Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 10),
                  child: Text('Or', style: MText.smSemibold.copyWith(color: m.mutedForeground)),
                ),
                Expanded(child: Divider(color: m.border, height: 1)),
              ],
            ),
          ),
          Material(
            color: Colors.transparent,
            child: InkWell(
              onTap: onScan,
              borderRadius: BorderRadius.circular(MRadius.lg),
              child: Ink(
                padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 20),
                decoration: box,
                child: const _OptionHeading(icon: LucideIcons.scanLine, title: 'Scan QR code', subtitle: 'Open your camera to scan'),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// Icon in a lavender circle, a short divider, then a title and a hint.
class _OptionHeading extends StatelessWidget {
  const _OptionHeading({required this.icon, required this.title, required this.subtitle});

  final IconData icon;
  final String title;
  final String subtitle;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    return Row(
      children: [
        const SizedBox(width: 12),
        Container(
          width: 50,
          height: 50,
          decoration: BoxDecoration(color: m.secondary, shape: BoxShape.circle, border: Border.all(color: m.background)),
          child: Icon(icon, size: 28, color: m.primary),
        ),
        Container(width: 1, height: 56, margin: const EdgeInsets.symmetric(horizontal: 16), color: m.border),
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(title, style: MText.lgSemibold),
              Text(subtitle, style: MText.sm.copyWith(color: m.mutedForeground)),
            ],
          ),
        ),
      ],
    );
  }
}
