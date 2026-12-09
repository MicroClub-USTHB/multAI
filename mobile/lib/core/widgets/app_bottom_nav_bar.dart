import 'package:flutter/material.dart';

import '../../l10n/app_localizations.dart';
import '../constants/nav_items.dart';
import '../design/tokens.dart';
import '../router/app_routes.dart';

/// Figma "nav bar": a floating bar with a 16 px radius. The active tab is a
/// primary pill with its label; the others are icons. The pill grows and the
/// label slides in.
class AppBottomNavBar extends StatelessWidget {
  final int currentIndex;
  final ValueChanged<int> onTap;

  const AppBottomNavBar({super.key, required this.currentIndex, required this.onTap});

  /// Height the page should leave free under its content.
  static const double reserved = 96;

  String _localizedLabel(BuildContext context, NavItemData item) {
    final l10n = AppLocalizations.of(context);
    if (l10n == null) return item.label;
    return switch (item.route) {
      AppRoutes.home => l10n.navHome,
      AppRoutes.events => l10n.navEvents,
      AppRoutes.gallery => l10n.navGallery,
      AppRoutes.account => l10n.navProfile,
      _ => item.label,
    };
  }

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    return SafeArea(
      top: false,
      minimum: const EdgeInsets.only(bottom: 12),
      child: Center(
        heightFactor: 1,
        child: Container(
          constraints: const BoxConstraints(maxWidth: 362),
          margin: const EdgeInsets.symmetric(horizontal: 16),
          padding: const EdgeInsets.all(8),
          decoration: BoxDecoration(
            color: m.background,
            borderRadius: BorderRadius.circular(MRadius.xxl),
            border: Border.all(color: m.border),
            boxShadow: MShadows.md,
          ),
          child: Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              for (var i = 0; i < navItems.length; i++)
                Flexible(
                  flex: i == currentIndex ? 1 : 0,
                  fit: FlexFit.loose,
                  child: _Tab(
                    item: navItems[i],
                    label: _localizedLabel(context, navItems[i]),
                    active: i == currentIndex,
                    onTap: () => onTap(i),
                  ),
                ),
            ],
          ),
        ),
      ),
    );
  }
}

class _Tab extends StatefulWidget {
  const _Tab({required this.item, required this.label, required this.active, required this.onTap});

  final NavItemData item;
  final String label;
  final bool active;
  final VoidCallback onTap;

  @override
  State<_Tab> createState() => _TabState();
}

class _TabState extends State<_Tab> {
  bool _down = false;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    const curve = Cubic(0.2, 0.8, 0.2, 1);
    const duration = Duration(milliseconds: 300);
    final active = widget.active;
    final fg = active ? m.primaryForeground : m.primary;
    return Semantics(
      button: true,
      selected: active,
      label: widget.label,
      excludeSemantics: true,
      child: GestureDetector(
        onTapDown: (_) => setState(() => _down = true),
        onTapUp: (_) => setState(() => _down = false),
        onTapCancel: () => setState(() => _down = false),
        onTap: widget.onTap,
        child: AnimatedScale(
          scale: _down ? .95 : 1,
          duration: const Duration(milliseconds: 120),
          child: AnimatedContainer(
            duration: duration,
            curve: curve,
            height: 48,
            padding: const EdgeInsets.symmetric(horizontal: 18),
            decoration: BoxDecoration(
              color: active ? m.primary : Colors.transparent,
              borderRadius: BorderRadius.circular(MRadius.xl),
              boxShadow: active ? MShadows.tabPill : null,
            ),
            foregroundDecoration: active
                ? BoxDecoration(
                    borderRadius: BorderRadius.circular(MRadius.xl),
                    gradient: RadialGradient(
                      radius: 1.2,
                      colors: [Colors.transparent, Colors.white.withValues(alpha: .18)],
                    ),
                  )
                : null,
            child: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                TweenAnimationBuilder<Color?>(
                  tween: ColorTween(end: fg),
                  duration: duration,
                  builder: (context, c, _) => Icon(widget.item.icon, size: 24, color: c),
                ),
                if (active)
                  Flexible(
                    child: Padding(
                      padding: const EdgeInsetsDirectional.only(start: 8),
                      child: Text(
                        widget.label,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: MText.smMedium.copyWith(color: fg),
                      ),
                    ),
                  ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
