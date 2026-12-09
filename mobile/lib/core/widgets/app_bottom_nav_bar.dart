import 'package:flutter/material.dart';

import '../constants/nav_items.dart';
import '../design/tokens.dart';

/// Figma "nav bar": a floating bar with a 16 px radius. The active tab is a
/// primary pill with its label; the others are icons. The pill grows and the
/// label slides in.
class AppBottomNavBar extends StatelessWidget {
  final int currentIndex;
  final ValueChanged<int> onTap;

  const AppBottomNavBar({super.key, required this.currentIndex, required this.onTap});

  /// Height the page should leave free under its content.
  static const double reserved = 96;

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
                _Tab(item: navItems[i], active: i == currentIndex, onTap: () => onTap(i)),
            ],
          ),
        ),
      ),
    );
  }
}

class _Tab extends StatefulWidget {
  const _Tab({required this.item, required this.active, required this.onTap});

  final NavItemData item;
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
      label: widget.item.label,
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
              boxShadow: active ? const [BoxShadow(color: Color(0x40000000), offset: Offset(0, 3), blurRadius: 2)] : null,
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
                AnimatedSize(
                  duration: duration,
                  curve: curve,
                  child: active
                      ? Padding(
                          padding: const EdgeInsets.only(left: 8),
                          child: Text(widget.item.label, style: MText.smMedium.copyWith(color: fg)),
                        )
                      : const SizedBox.shrink(),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
