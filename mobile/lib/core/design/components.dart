import 'package:flutter/material.dart';
import 'package:lucide_icons_flutter/lucide_icons.dart';

import 'mascot.dart';
import 'tokens.dart';

enum MButtonVariant { primary, secondary, outline, destructive, ghost }

enum MButtonSize { lg, md, sm }

/// Figma "Button": lg is the full-width 44 px form button, md 40 px, sm the
/// 28 px card button. Radius 8 (6 for sm).
class MButton extends StatelessWidget {
  const MButton({
    super.key,
    required this.label,
    this.onPressed,
    this.variant = MButtonVariant.primary,
    this.size = MButtonSize.lg,
    this.icon,
    this.loading = false,
    this.expand,
  });

  final String label;
  final VoidCallback? onPressed;
  final MButtonVariant variant;
  final MButtonSize size;
  final IconData? icon;
  final bool loading;
  final bool? expand;

  @override
  Widget build(BuildContext context) {
    final enabled = onPressed != null && !loading;
    final (bg, fg, border) = switch (variant) {
      MButtonVariant.primary => (MColors.primary, MColors.primaryForeground, MColors.primary),
      MButtonVariant.secondary => (MColors.secondary, MColors.secondaryForeground, MColors.secondary),
      MButtonVariant.outline => (MColors.background, MColors.foreground, MColors.border),
      MButtonVariant.destructive => (MColors.destructive, Colors.white, MColors.destructive),
      MButtonVariant.ghost => (Colors.transparent, MColors.foreground, Colors.transparent),
    };
    final disabledPrimary = !enabled && variant == MButtonVariant.primary && !loading;
    final height = switch (size) {
      MButtonSize.lg => 44.0,
      MButtonSize.md => 40.0,
      MButtonSize.sm => 28.0,
    };
    final text = switch (size) {
      MButtonSize.sm => MText.xs.copyWith(fontWeight: FontWeight.w500),
      MButtonSize.md => MText.smMedium,
      MButtonSize.lg => MText.mdMedium,
    };
    final radius = size == MButtonSize.sm ? MRadius.md : MRadius.lg;
    final full = expand ?? size == MButtonSize.lg;
    final color = disabledPrimary ? MColors.muted : bg;
    final textColor = disabledPrimary ? MColors.mutedForeground : fg;

    return SizedBox(
      height: height,
      width: full ? double.infinity : null,
      child: Material(
        color: color,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(radius),
          side: BorderSide(color: disabledPrimary ? MColors.border : border),
        ),
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: enabled ? onPressed : null,
          child: Padding(
            padding: EdgeInsets.symmetric(horizontal: size == MButtonSize.sm ? 10 : 18),
            child: Row(
              mainAxisSize: full ? MainAxisSize.max : MainAxisSize.min,
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                if (loading) ...[
                  SizedBox.square(dimension: 16, child: CircularProgressIndicator(strokeWidth: 2, color: textColor)),
                  const SizedBox(width: 8),
                ] else if (icon != null) ...[
                  Icon(icon, size: size == MButtonSize.sm ? 14 : 16, color: textColor),
                  const SizedBox(width: 8),
                ],
                Flexible(child: Text(label, style: text.copyWith(color: textColor), overflow: TextOverflow.ellipsis)),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

/// Figma "Input field": label (paragraph-md medium), then a 44 px field with
/// #F9FAFF fill, 1 px #E6E9FF border, radius 8 and shadow xs.
class MInput extends StatefulWidget {
  const MInput({
    super.key,
    this.label,
    this.hint,
    this.icon,
    this.controller,
    this.obscure = false,
    this.error,
    this.keyboardType,
    this.textInputAction,
    this.onChanged,
    this.onSubmitted,
    this.focusNode,
    this.autofillHints,
    this.enabled = true,
  });

  final String? label;
  final String? hint;
  final IconData? icon;
  final TextEditingController? controller;
  final bool obscure;
  final String? error;
  final TextInputType? keyboardType;
  final TextInputAction? textInputAction;
  final ValueChanged<String>? onChanged;
  final ValueChanged<String>? onSubmitted;
  final FocusNode? focusNode;
  final Iterable<String>? autofillHints;
  final bool enabled;

  @override
  State<MInput> createState() => _MInputState();
}

class _MInputState extends State<MInput> {
  late bool _hidden = widget.obscure;
  late final FocusNode _focus = widget.focusNode ?? FocusNode();

  @override
  void initState() {
    super.initState();
    _focus.addListener(() => setState(() {}));
  }

  @override
  void dispose() {
    if (widget.focusNode == null) _focus.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final hasError = widget.error != null;
    final focused = _focus.hasFocus;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      mainAxisSize: MainAxisSize.min,
      children: [
        if (widget.label != null) ...[
          Text(widget.label!, style: MText.mdMedium),
          const SizedBox(height: 6),
        ],
        AnimatedContainer(
          duration: const Duration(milliseconds: 150),
          height: 44,
          decoration: BoxDecoration(
            color: MColors.input,
            borderRadius: BorderRadius.circular(MRadius.lg),
            border: Border.all(
              color: hasError ? MColors.destructive : (focused ? MColors.primary.withValues(alpha: .5) : MColors.border),
            ),
            boxShadow: [
              ...MShadows.xs,
              if (focused || hasError)
                BoxShadow(color: hasError ? MColors.destructive.withValues(alpha: .15) : MColors.ring, spreadRadius: 4),
            ],
          ),
          padding: const EdgeInsets.symmetric(horizontal: 14),
          child: Row(
            children: [
              if (widget.icon != null) ...[
                Icon(widget.icon, size: 20, color: MColors.mutedForeground),
                const SizedBox(width: 8),
              ],
              Expanded(
                child: TextField(
                  controller: widget.controller,
                  focusNode: _focus,
                  enabled: widget.enabled,
                  obscureText: _hidden,
                  keyboardType: widget.keyboardType,
                  textInputAction: widget.textInputAction,
                  onChanged: widget.onChanged,
                  onSubmitted: widget.onSubmitted,
                  autofillHints: widget.autofillHints,
                  style: MText.md,
                  cursorColor: MColors.primary,
                  decoration: InputDecoration(
                    isCollapsed: true,
                    border: InputBorder.none,
                    hintText: widget.hint,
                    hintStyle: MText.md.copyWith(color: MColors.mutedForeground),
                  ),
                ),
              ),
              if (widget.obscure)
                GestureDetector(
                  onTap: () => setState(() => _hidden = !_hidden),
                  child: Padding(
                    padding: const EdgeInsets.only(left: 8),
                    child: Icon(
                      _hidden ? LucideIcons.eye : LucideIcons.eyeOff,
                      size: 16,
                      color: MColors.mutedForeground,
                      semanticLabel: _hidden ? 'Show password' : 'Hide password',
                    ),
                  ),
                ),
            ],
          ),
        ),
        if (hasError) ...[
          const SizedBox(height: 6),
          Text(widget.error!, style: MText.sm.copyWith(color: MColors.destructive)),
        ],
      ],
    );
  }
}

/// Figma "Tabs": a muted strip; the active tab is cyan on a pale cyan chip.
class MTabs<T> extends StatelessWidget {
  const MTabs({super.key, required this.options, required this.value, required this.onChanged, this.scrollable = false});

  final List<(T, String)> options;
  final T value;
  final ValueChanged<T> onChanged;
  final bool scrollable;

  @override
  Widget build(BuildContext context) {
    final tabs = [
      for (final (v, label) in options)
        _Tab(label: label, active: v == value, onTap: () => onChanged(v), expand: !scrollable),
    ];
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 4),
      decoration: BoxDecoration(color: MColors.muted, borderRadius: BorderRadius.circular(MRadius.lg)),
      child: scrollable
          ? SingleChildScrollView(scrollDirection: Axis.horizontal, child: Row(children: tabs))
          : Row(children: tabs),
    );
  }
}

class _Tab extends StatelessWidget {
  const _Tab({required this.label, required this.active, required this.onTap, required this.expand});

  final String label;
  final bool active;
  final VoidCallback onTap;
  final bool expand;

  @override
  Widget build(BuildContext context) {
    final chip = GestureDetector(
      onTap: onTap,
      behavior: HitTestBehavior.opaque,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 200),
        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 6),
        alignment: Alignment.center,
        decoration: BoxDecoration(
          color: active ? MColors.accent : Colors.transparent,
          border: Border.all(color: active ? MColors.border : Colors.transparent),
          borderRadius: BorderRadius.circular(MRadius.md),
        ),
        child: Text(
          label,
          maxLines: 1,
          style: MText.smMedium.copyWith(color: active ? MColors.accentForeground : MColors.mutedForeground),
        ),
      ),
    );
    return expand ? Expanded(child: chip) : chip;
  }
}

/// Figma "Switch": 46 × 25, primary when on.
class MSwitch extends StatelessWidget {
  const MSwitch({super.key, required this.value, required this.onChanged, this.semanticLabel});

  final bool value;
  final ValueChanged<bool>? onChanged;
  final String? semanticLabel;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      toggled: value,
      label: semanticLabel,
      child: GestureDetector(
        onTap: onChanged == null ? null : () => onChanged!(!value),
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 200),
          width: 46,
          height: 25,
          padding: const EdgeInsets.all(2),
          decoration: BoxDecoration(
            color: value ? MColors.primary : MColors.secondary,
            borderRadius: BorderRadius.circular(25),
            border: Border.all(color: value ? MColors.primary : MColors.border),
          ),
          child: AnimatedAlign(
            duration: const Duration(milliseconds: 200),
            curve: const Cubic(0.2, 0.8, 0.2, 1),
            alignment: value ? Alignment.centerRight : Alignment.centerLeft,
            child: Container(
              width: 19,
              height: 19,
              decoration: const BoxDecoration(color: Colors.white, shape: BoxShape.circle, boxShadow: MShadows.xs),
            ),
          ),
        ),
      ),
    );
  }
}

/// Figma title row: back chevron, header-sm bold in primary, actions, muted line.
class MPageHeader extends StatelessWidget {
  const MPageHeader({super.key, required this.title, this.subtitle, this.onBack, this.actions = const []});

  final String title;
  final String? subtitle;
  final VoidCallback? onBack;
  final List<Widget> actions;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(27, 16, 27, 20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              if (onBack != null) ...[
                GestureDetector(
                  onTap: onBack,
                  behavior: HitTestBehavior.opaque,
                  child: const Padding(
                    padding: EdgeInsets.only(right: 11),
                    child: Icon(LucideIcons.chevronLeft, size: 28, color: MColors.primary, semanticLabel: 'Back'),
                  ),
                ),
              ],
              Expanded(
                child: Text(title, style: MText.hSmBold.copyWith(color: MColors.primary), maxLines: 1, overflow: TextOverflow.ellipsis),
              ),
              for (final a in actions) ...[const SizedBox(width: 7), a],
            ],
          ),
          if (subtitle != null) ...[
            const SizedBox(height: 8),
            Text(subtitle!, style: MText.sm.copyWith(color: MColors.mutedForeground)),
          ],
        ],
      ),
    );
  }
}

/// Figma round icon button (search, filter): muted fill, thin border.
class MRoundIconButton extends StatelessWidget {
  const MRoundIconButton({super.key, required this.icon, required this.onTap, required this.label, this.active = false});

  final IconData icon;
  final VoidCallback onTap;
  final String label;
  final bool active;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      button: true,
      label: label,
      child: GestureDetector(
        onTap: onTap,
        child: Container(
          width: 40,
          height: 40,
          decoration: BoxDecoration(
            color: active ? MColors.primary : MColors.muted,
            shape: BoxShape.circle,
            border: Border.all(color: active ? MColors.primary : MColors.border, width: .6),
          ),
          child: Icon(icon, size: 23.5, color: active ? Colors.white : MColors.primary),
        ),
      ),
    );
  }
}

/// Figma pagination: Back, three page numbers (current in primary), Next.
class MPagination extends StatelessWidget {
  const MPagination({super.key, required this.page, required this.pages, required this.onPage});

  final int page;
  final int pages;
  final ValueChanged<int> onPage;

  @override
  Widget build(BuildContext context) {
    if (pages <= 1) return const SizedBox.shrink();
    final start = (page - 1).clamp(1, (pages - 2).clamp(1, pages));
    final numbers = [for (var i = 0; i < (pages < 3 ? pages : 3); i++) start + i];
    Widget item(String text, {bool current = false, VoidCallback? onTap, IconData? before, IconData? after}) => GestureDetector(
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
        decoration: BoxDecoration(
          color: current ? MColors.primary : Colors.transparent,
          borderRadius: BorderRadius.circular(MRadius.md),
          boxShadow: current ? const [BoxShadow(color: Color(0x14000000), offset: Offset(0, 4), blurRadius: 6)] : null,
        ),
        child: Opacity(
          opacity: onTap == null && !current ? .4 : 1,
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              if (before != null) Icon(before, size: 16, color: MColors.foreground),
              if (before != null) const SizedBox(width: 4),
              Text(text, style: MText.md.copyWith(color: current ? Colors.white : MColors.foreground)),
              if (after != null) const SizedBox(width: 4),
              if (after != null) Icon(after, size: 16, color: MColors.foreground),
            ],
          ),
        ),
      ),
    );
    return Padding(
      padding: const EdgeInsets.all(16),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          item('Back', before: LucideIcons.chevronLeft, onTap: page > 1 ? () => onPage(page - 1) : null),
          const SizedBox(width: 16),
          for (final n in numbers) ...[
            item('$n', current: n == page, onTap: () => onPage(n)),
            if (n != numbers.last) const SizedBox(width: 16),
          ],
          const SizedBox(width: 16),
          item('Next', after: LucideIcons.chevronRight, onTap: page < pages ? () => onPage(page + 1) : null),
        ],
      ),
    );
  }
}

/// Figma empty state: the sad mascot, a muted line and an action.
class MEmptyState extends StatelessWidget {
  const MEmptyState({super.key, required this.title, this.action});

  final String title;
  final Widget? action;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 48, horizontal: 24),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          const Mascot(height: 72, mood: MascotMood.sad),
          const SizedBox(height: 20),
          Text(title, style: MText.sm.copyWith(color: MColors.mutedForeground), textAlign: TextAlign.center),
          if (action != null) ...[const SizedBox(height: 16), action!],
        ],
      ),
    );
  }
}
