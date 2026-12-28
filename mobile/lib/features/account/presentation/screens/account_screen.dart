import 'package:extended_image/extended_image.dart';
import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:go_router/go_router.dart';
import 'package:image_cropper/image_cropper.dart';
import 'package:image_picker/image_picker.dart';
import 'package:lucide_icons_flutter/lucide_icons.dart';

import '../../../../core/cubits/locale_cubit.dart';
import '../../../../core/cubits/theme_cubit.dart';
import '../../../../core/design/components.dart';
import '../../../../core/design/mascot.dart';
import '../../../../core/design/tokens.dart';
import '../../../../core/network/api_client.dart';
import '../../../../core/router/app_routes.dart';
import '../../../../core/widgets/app_bottom_nav_bar.dart';
import '../../../../di/injection_container.dart';
import '../../../events/presentation/bloc/events_bloc.dart';
import '../../../member/data/member_api.dart';
import '../../../member/data/member_models.dart';
import '../../../member/presentation/backup_sheet.dart';
import '../bloc/account_bloc.dart';

/// Figma ui / account page ("Profile"): avatar, name, e-mail and the theme
/// switch; Joined events | Pending Approvals; then grouped rows and Log out.
class AccountScreen extends StatefulWidget {
  const AccountScreen({super.key});

  @override
  State<AccountScreen> createState() => _AccountScreenState();
}

class _AccountScreenState extends State<AccountScreen> {
  MemberPreferences? _prefs;
  int? _pending;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      final account = context.read<AccountBloc>().state;
      if (account is AccountInitial || account is AccountError) context.read<AccountBloc>().add(LoadAccountData());
      final events = context.read<EventsBloc>().state;
      if (events is EventsInitial) context.read<EventsBloc>().add(GetUserEventsRequested());
    });
    _loadExtras();
  }

  Future<void> _loadExtras() async {
    final api = sl<MemberApi>();
    try {
      final prefs = await api.preferences();
      if (mounted) setState(() => _prefs = prefs);
    } catch (_) {}
    try {
      final n = await api.pendingApprovalCount();
      if (mounted) setState(() => _pending = n);
    } catch (_) {}
  }

  Future<void> _setPrefs(Map<String, bool> changes, MemberPreferences optimistic) async {
    final before = _prefs;
    setState(() => _prefs = optimistic);
    try {
      final saved = await sl<MemberApi>().updatePreferences(changes);
      if (mounted) setState(() => _prefs = saved);
    } catch (_) {
      if (!mounted) return;
      setState(() => _prefs = before);
      showMToast(context, 'Couldn’t save the setting.', error: true);
    }
  }

  Future<void> _pickAvatar() async {
    final bloc = context.read<AccountBloc>();
    final source = await showMSheet<ImageSource>(
      context,
      title: 'Profile photo',
      builder: (ctx) => Column(
        children: [
          _SheetOption(icon: LucideIcons.camera, label: 'Take a photo', onTap: () => Navigator.pop(ctx, ImageSource.camera)),
          _SheetOption(icon: LucideIcons.images, label: 'Choose from gallery', onTap: () => Navigator.pop(ctx, ImageSource.gallery)),
        ],
      ),
    );
    if (source == null || !mounted) return;
    try {
      final picked = await ImagePicker().pickImage(source: source, maxWidth: 2048, maxHeight: 2048);
      if (picked == null || !mounted) return;
      final cropped = await ImageCropper().cropImage(
        sourcePath: picked.path,
        maxWidth: 1024,
        maxHeight: 1024,
        aspectRatio: const CropAspectRatio(ratioX: 1, ratioY: 1),
        compressFormat: ImageCompressFormat.jpg,
        uiSettings: [
          AndroidUiSettings(
            toolbarTitle: 'Profile photo',
            lockAspectRatio: true,
            initAspectRatio: CropAspectRatioPreset.square,
            aspectRatioPresets: const [CropAspectRatioPreset.square],
            hideBottomControls: true,
          ),
          IOSUiSettings(title: 'Profile photo', aspectRatioLockEnabled: true, resetAspectRatioEnabled: false),
        ],
      );
      if (cropped != null) bloc.add(UploadAvatar(filePath: cropped.path));
    } catch (_) {
      if (mounted) showMToast(context, 'Couldn’t update your photo.', error: true);
    }
  }

  void _editProfile(String name, String email) {
    final controller = TextEditingController(text: name);
    showMSheet<void>(
      context,
      title: 'Edit profile',
      description: 'This is how the team sees you.',
      builder: (ctx) => Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          MInput(label: 'Full name', icon: LucideIcons.user, controller: controller, autofocus: true, textCapitalization: TextCapitalization.words),
          const SizedBox(height: 16),
          MInput(label: 'Email', icon: LucideIcons.mail, controller: TextEditingController(text: email), enabled: false),
        ],
      ),
      footer: (ctx) => MButton(
        label: 'Save changes',
        onPressed: () {
          final v = controller.text.trim();
          if (v.isEmpty) return;
          context.read<AccountBloc>().add(UpdateProfileRequested(name: v));
          Navigator.pop(ctx);
        },
      ),
    ).whenComplete(controller.dispose);
  }

  void _notificationSettings() {
    showMSheet<void>(
      context,
      title: 'Notifications',
      description: 'Choose which push notifications you get. They always stay in the app.',
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setSheet) {
          final p = _prefs ?? const MemberPreferences();
          Future<void> set(Map<String, bool> changes, MemberPreferences next) async {
            setSheet(() {});
            await _setPrefs(changes, next);
            setSheet(() {});
          }

          return _Group(
            children: [
              _SwitchRow(
                icon: LucideIcons.bell,
                title: 'All notifications',
                value: p.notifyAll,
                onChanged: (v) => set({'notify_all': v}, p.copyWith(notifyAll: v)),
              ),
              _SwitchRow(
                icon: LucideIcons.images,
                title: 'New pictures of me',
                value: p.notifyNewPictures,
                onChanged: p.notifyAll ? (v) => set({'notify_new_pictures': v}, p.copyWith(notifyNewPictures: v)) : null,
              ),
              _SwitchRow(
                icon: LucideIcons.shieldCheck,
                title: 'Photos needing my approval',
                value: p.notifyNeedsApproval,
                onChanged: p.notifyAll ? (v) => set({'notify_needs_approval': v}, p.copyWith(notifyNeedsApproval: v)) : null,
              ),
              _SwitchRow(
                icon: LucideIcons.circleCheck,
                title: 'Group photos fully approved',
                value: p.notifyFullyApproved,
                onChanged: p.notifyAll ? (v) => set({'notify_fully_approved': v}, p.copyWith(notifyFullyApproved: v)) : null,
              ),
            ],
          );
        },
      ),
    );
  }

  void _language() {
    final cubit = context.read<LocaleCubit>();
    showMSheet<void>(
      context,
      title: 'Language',
      builder: (ctx) => Column(
        children: [
          for (final (code, label) in const [('en', 'English'), ('fr', 'Français'), ('ar', 'العربية')])
            _SheetOption(
              icon: cubit.state.languageCode == code ? LucideIcons.circleCheck : LucideIcons.circle,
              label: label,
              onTap: () {
                cubit.setLocale(Locale(code));
                Navigator.pop(ctx);
              },
            ),
        ],
      ),
    );
  }

  void _logout() {
    showMDialog<void>(
      context,
      title: 'Are you sure you want to log out ?',
      actions: (ctx) => [
        MButton(label: 'Cancel', variant: MButtonVariant.secondary, size: MButtonSize.md, onPressed: () => Navigator.pop(ctx)),
        MButton(
          label: 'Log out',
          variant: MButtonVariant.destructive,
          size: MButtonSize.md,
          onPressed: () {
            Navigator.pop(ctx);
            context.read<AccountBloc>().add(LogoutRequested());
          },
        ),
      ],
    );
  }

  @override
  Widget build(BuildContext context) {
    return BlocConsumer<AccountBloc, AccountState>(
      listener: (context, state) {
        if (state is AccountLoggedOut) context.go(AppRoutes.login);
        if (state is AccountError) showMToast(context, state.errorPresentation.description, error: true);
        if (state is AccountCacheCleared) showMToast(context, 'Freed ${state.storageFreed} (${state.filesRemoved} files)');
      },
      builder: (context, state) {
        final (name, email, avatar, cacheKey) = switch (state) {
          AccountLoaded s => (s.name, s.email, s.avatarUrl, s.avatarCacheKey),
          AccountAvatarUploading s => (s.name, s.email, s.avatarUrl, s.avatarCacheKey),
          AccountProfileUpdating s => (s.name, s.email, s.avatarUrl, s.avatarCacheKey),
          _ => ('', '', null, null),
        };
        final events = context.watch<EventsBloc>().state;
        final joined = events is EventsLoaded ? events.activeEvents.length + events.archivedEvents.length : null;
        final token = sl<ApiClient>().currentAccessToken;
        return ProfileView(
          name: name,
          email: email,
          avatar: avatar == null
              ? null
              : ExtendedNetworkImageProvider(
                  avatar,
                  headers: token == null ? null : {'Authorization': 'Bearer $token'},
                  cacheKey: cacheKey,
                  cache: true,
                ),
          uploadingAvatar: state is AccountAvatarUploading,
          loading: state is AccountLoading || state is AccountInitial,
          dark: context.watch<ThemeCubit>().state == ThemeMode.dark,
          joinedEvents: joined,
          pendingApprovals: _pending,
          prefs: _prefs,
          cacheSize: state is AccountLoaded ? state.cacheSize : null,
          clearingCache: state is AccountCacheClearing,
          language: switch (context.watch<LocaleCubit>().state.languageCode) {
            'fr' => 'Français',
            'ar' => 'العربية',
            _ => 'English',
          },
          onTheme: (dark) => context.read<ThemeCubit>().setThemeMode(dark ? ThemeMode.dark : ThemeMode.light),
          onAvatar: _pickAvatar,
          onEdit: () => _editProfile(name, email),
          onApprovals: () async {
            await context.push(AppRoutes.photoApproval);
            _loadExtras();
          },
          onFavorites: () => context.push(AppRoutes.favorites),
          onAlbums: () => context.push(AppRoutes.albums),
          onUploads: () => context.push(AppRoutes.uploads),
          onBackup: () => showBackupSheet(context),
          onAutoApprove: (v) => _setPrefs({'auto_approve_group_photos': v}, (_prefs ?? const MemberPreferences()).copyWith(autoApproveGroupPhotos: v)),
          onNotifications: _notificationSettings,
          onAllNotifications: () => context.push(AppRoutes.notifications),
          onLanguage: _language,
          onRetakeFace: () => context.push('${AppRoutes.faceEnrollment}?retake=1'),
          onClearCache: () => context.read<AccountBloc>().add(ClearImageCacheRequested()),
          onLogout: _logout,
        );
      },
    );
  }
}

/// The Profile layout without blocs (golden tests render it).
class ProfileView extends StatelessWidget {
  const ProfileView({
    super.key,
    required this.name,
    required this.email,
    this.avatar,
    this.uploadingAvatar = false,
    this.loading = false,
    this.dark = false,
    this.joinedEvents,
    this.pendingApprovals,
    this.prefs,
    this.cacheSize,
    this.clearingCache = false,
    this.language = 'English',
    required this.onTheme,
    required this.onAvatar,
    required this.onEdit,
    required this.onApprovals,
    required this.onFavorites,
    required this.onAlbums,
    required this.onUploads,
    required this.onBackup,
    required this.onAutoApprove,
    required this.onNotifications,
    required this.onAllNotifications,
    required this.onLanguage,
    required this.onRetakeFace,
    required this.onClearCache,
    required this.onLogout,
  });

  final String name;
  final String email;
  final ImageProvider? avatar;
  final bool uploadingAvatar;
  final bool loading;
  final bool dark;
  final int? joinedEvents;
  final int? pendingApprovals;
  final MemberPreferences? prefs;
  final String? cacheSize;
  final bool clearingCache;
  final String language;
  final ValueChanged<bool> onTheme;
  final VoidCallback onAvatar;
  final VoidCallback onEdit;
  final VoidCallback onApprovals;
  final VoidCallback onFavorites;
  final VoidCallback onAlbums;
  final VoidCallback onUploads;
  final VoidCallback onBackup;
  final ValueChanged<bool> onAutoApprove;
  final VoidCallback onNotifications;
  final VoidCallback onAllNotifications;
  final VoidCallback onLanguage;
  final VoidCallback onRetakeFace;
  final VoidCallback onClearCache;
  final VoidCallback onLogout;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    final wide = MediaQuery.sizeOf(context).width >= 900;
    final left = [
      _identity(context),
      const SizedBox(height: 28),
      _stats(context),
      const SizedBox(height: 28),
      _Section(
        title: 'My photos',
        children: [
          _LinkRow(icon: LucideIcons.heart, title: 'Favorites', onTap: onFavorites),
          _LinkRow(icon: LucideIcons.folderHeart, title: 'My Albums', onTap: onAlbums),
          _LinkRow(icon: LucideIcons.imageUp, title: 'My uploads', onTap: onUploads),
          _LinkRow(icon: LucideIcons.cloudDownload, title: 'Backup', onTap: onBackup),
        ],
      ),
      const SizedBox(height: 28),
      _Section(
        title: 'Approvals',
        children: [
          _LinkRow(icon: LucideIcons.shieldCheck, title: 'Photo approvals', count: pendingApprovals, onTap: onApprovals),
          _SwitchRow(
            icon: LucideIcons.users,
            title: 'Auto-approve group photos',
            subtitle: 'Say yes for you when you’re in a group photo',
            value: prefs?.autoApproveGroupPhotos ?? false,
            onChanged: prefs == null ? null : onAutoApprove,
          ),
        ],
      ),
    ];
    final right = [
      _Section(
        title: 'Settings',
        children: [
          _LinkRow(icon: LucideIcons.bellRing, title: 'Notification settings', onTap: onNotifications),
          _LinkRow(icon: LucideIcons.bell, title: 'All notifications', onTap: onAllNotifications),
          _LinkRow(icon: LucideIcons.languages, title: 'Language', trailing: language, onTap: onLanguage),
          _LinkRow(icon: LucideIcons.scanFace, title: 'Retake your face', onTap: onRetakeFace),
        ],
      ),
      const SizedBox(height: 28),
      _Section(
        title: 'Storage',
        children: [
          _LinkRow(
            icon: LucideIcons.hardDrive,
            title: 'Clear photo cache',
            trailing: clearingCache ? 'Clearing…' : cacheSize,
            onTap: clearingCache ? null : onClearCache,
          ),
        ],
      ),
      const SizedBox(height: 28),
      _Section(
        title: 'More',
        children: [_LinkRow(icon: LucideIcons.logOut, title: 'Log out', danger: true, onTap: onLogout)],
      ),
    ];
    return Scaffold(
      backgroundColor: m.background,
      body: SafeArea(
        bottom: false,
        child: CustomScrollView(
          slivers: [
            const SliverToBoxAdapter(child: MPageHeader(title: 'Profile')),
            SliverPadding(
              padding: const EdgeInsets.fromLTRB(24, 0, 24, AppBottomNavBar.reserved + 8),
              sliver: SliverToBoxAdapter(
                child: MRiseIn(
                  child: wide
                      ? Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: left)),
                            const SizedBox(width: 40),
                            Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: right)),
                          ],
                        )
                      : Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [...left, const SizedBox(height: 28), ...right]),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _identity(BuildContext context) {
    final m = context.m;
    return Row(
      children: [
        Semantics(
          button: true,
          label: 'Change profile photo',
          child: GestureDetector(
            onTap: uploadingAvatar ? null : onAvatar,
            child: SizedBox.square(
              dimension: 58,
              child: Stack(
                children: [
                  Container(
                    width: 56,
                    height: 56,
                    decoration: BoxDecoration(shape: BoxShape.circle, color: m.secondary),
                    clipBehavior: Clip.antiAlias,
                    alignment: Alignment.center,
                    child: avatar != null
                        ? Image(image: avatar!, fit: BoxFit.cover, width: 56, height: 56, errorBuilder: (_, _, _) => const Mascot(height: 34, animate: false))
                        : const Mascot(height: 34, animate: false),
                  ),
                  Positioned(
                    right: 0,
                    bottom: 0,
                    child: Container(
                      width: 22,
                      height: 22,
                      decoration: BoxDecoration(color: m.primary, shape: BoxShape.circle, border: Border.all(color: m.background, width: 2)),
                      alignment: Alignment.center,
                      child: uploadingAvatar
                          ? SizedBox.square(dimension: 10, child: CircularProgressIndicator(strokeWidth: 1.5, color: m.primaryForeground))
                          : Icon(LucideIcons.camera, size: 11, color: m.primaryForeground),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
        const SizedBox(width: 20),
        Expanded(
          child: GestureDetector(
            onTap: onEdit,
            behavior: HitTestBehavior.opaque,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Flexible(
                      child: loading
                          ? const MSkeleton(width: 140, height: 28)
                          : Text(
                              name.isEmpty ? 'Add your name' : name,
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                              style: MText.hXsSemibold.copyWith(color: name.isEmpty ? m.mutedForeground : m.foreground),
                            ),
                    ),
                    const SizedBox(width: 8),
                    Icon(LucideIcons.pencil, size: 16, color: m.mutedForeground.withValues(alpha: .7)),
                  ],
                ),
                const SizedBox(height: 6),
                Text(email, maxLines: 1, overflow: TextOverflow.ellipsis, style: MText.smMedium.copyWith(color: m.mutedForeground)),
              ],
            ),
          ),
        ),
        const SizedBox(width: 12),
        ThemeToggle(dark: dark, onChanged: onTheme),
      ],
    );
  }

  Widget _stats(BuildContext context) {
    final m = context.m;
    Widget stat(String label, int? value, {bool accent = false}) => Column(
      children: [
        TweenAnimationBuilder<double>(
          tween: Tween(end: (value ?? 0).toDouble()),
          duration: const Duration(milliseconds: 700),
          curve: Curves.easeOutCubic,
          builder: (context, v, _) => Text(
            value == null ? '–' : '${v.round()}',
            style: MText.xlSemibold.copyWith(
              fontWeight: FontWeight.w700,
              height: 1,
              color: accent ? m.accentForeground : m.foreground,
              fontFeatures: const [FontFeature.tabularFigures()],
            ),
          ),
        ),
        const SizedBox(height: 6),
        Text(label, style: MText.smSemibold.copyWith(color: m.mutedForeground)),
      ],
    );
    return Container(
      padding: const EdgeInsets.symmetric(vertical: 14),
      decoration: BoxDecoration(color: m.background, borderRadius: BorderRadius.circular(MRadius.md), border: Border.all(color: m.ring)),
      child: Row(
        children: [
          Expanded(child: stat('Joined events', joinedEvents)),
          Container(width: 1, height: 52, color: m.ring),
          Expanded(
            child: GestureDetector(onTap: onApprovals, behavior: HitTestBehavior.opaque, child: stat('Pending Approvals', pendingApprovals, accent: true)),
          ),
        ],
      ),
    );
  }
}

/// Figma theme switch: a pale pill whose knob holds the sun or the moon.
class ThemeToggle extends StatelessWidget {
  const ThemeToggle({super.key, required this.dark, required this.onChanged});

  final bool dark;
  final ValueChanged<bool> onChanged;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    return Semantics(
      toggled: dark,
      label: 'Dark theme',
      child: GestureDetector(
        onTap: () => onChanged(!dark),
        child: Container(
          width: 51,
          height: 28,
          padding: const EdgeInsets.all(1),
          decoration: BoxDecoration(color: m.secondary, borderRadius: BorderRadius.circular(14), border: Border.all(color: m.border)),
          child: AnimatedAlign(
            duration: const Duration(milliseconds: 300),
            curve: const Cubic(0.2, 0.8, 0.2, 1),
            alignment: dark ? Alignment.centerRight : Alignment.centerLeft,
            child: Container(
              width: 24,
              height: 24,
              decoration: BoxDecoration(color: m.background, shape: BoxShape.circle, boxShadow: MShadows.xs),
              child: AnimatedSwitcher(
                duration: const Duration(milliseconds: 260),
                transitionBuilder: (c, a) => RotationTransition(turns: Tween(begin: -.25, end: 0.0).animate(a), child: ScaleTransition(scale: a, child: c)),
                child: Icon(dark ? LucideIcons.moon : LucideIcons.sun, key: ValueKey(dark), size: 14, color: m.primary),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

/// Figma settings group: a 20 px title over a muted, rounded list with dividers.
class _Section extends StatelessWidget {
  const _Section({required this.title, required this.children});

  final String title;
  final List<Widget> children;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(title, style: MText.xlSemibold),
        const SizedBox(height: 8),
        _Group(children: children),
      ],
    );
  }
}

class _Group extends StatelessWidget {
  const _Group({required this.children});

  final List<Widget> children;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    return Container(
      decoration: BoxDecoration(color: m.muted, borderRadius: BorderRadius.circular(MRadius.lg)),
      clipBehavior: Clip.antiAlias,
      child: Column(
        children: [
          for (var i = 0; i < children.length; i++) ...[
            if (i > 0) Divider(height: 1, thickness: 1, color: m.border),
            children[i],
          ],
        ],
      ),
    );
  }
}

/// Figma row: icon, an 18 px label, an optional count or value, a chevron.
class _LinkRow extends StatelessWidget {
  const _LinkRow({required this.icon, required this.title, this.onTap, this.count, this.trailing, this.danger = false});

  final IconData icon;
  final String title;
  final VoidCallback? onTap;
  final int? count;
  final String? trailing;
  final bool danger;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    final color = danger ? m.destructive : m.foreground;
    return Material(
      color: Colors.transparent,
      child: InkWell(
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 16),
          child: Row(
            children: [
              Icon(icon, size: danger ? 24 : 22, color: color),
              const SizedBox(width: 10),
              Expanded(
                child: Text.rich(
                  TextSpan(
                    text: title,
                    children: [
                      if (count != null && count! > 0) TextSpan(text: ' ($count)', style: TextStyle(color: m.mutedForeground)),
                    ],
                  ),
                  style: MText.lgMedium.copyWith(color: color),
                ),
              ),
              if (trailing != null) ...[
                Text(trailing!, style: MText.sm.copyWith(color: m.mutedForeground)),
                const SizedBox(width: 4),
              ],
              Icon(LucideIcons.chevronRight, size: 24, color: m.foreground),
            ],
          ),
        ),
      ),
    );
  }
}

class _SwitchRow extends StatelessWidget {
  const _SwitchRow({required this.icon, required this.title, this.subtitle, required this.value, required this.onChanged});

  final IconData icon;
  final String title;
  final String? subtitle;
  final bool value;
  final ValueChanged<bool>? onChanged;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    return InkWell(
      onTap: onChanged == null ? null : () => onChanged!(!value),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 14),
        child: Row(
          children: [
            Icon(icon, size: 22, color: m.foreground),
            const SizedBox(width: 10),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(title, style: MText.lgMedium),
                  if (subtitle != null) Text(subtitle!, style: MText.xs.copyWith(color: m.mutedForeground)),
                ],
              ),
            ),
            const SizedBox(width: 8),
            MSwitch(value: value, onChanged: onChanged, semanticLabel: title),
          ],
        ),
      ),
    );
  }
}

class _SheetOption extends StatelessWidget {
  const _SheetOption({required this.icon, required this.label, required this.onTap});

  final IconData icon;
  final String label;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(MRadius.md),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 14),
        child: Row(
          children: [
            Icon(icon, size: 20, color: m.primary),
            const SizedBox(width: 12),
            Text(label, style: MText.mdMedium),
          ],
        ),
      ),
    );
  }
}
