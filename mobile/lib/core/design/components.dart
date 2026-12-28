import 'dart:ui' show ImageFilter;

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:lucide_icons_flutter/lucide_icons.dart';

import 'mascot.dart';
import 'tokens.dart';

enum MButtonVariant { primary, secondary, outline, destructive, ghost, inverted }

enum MButtonSize { lg, md, sm }

/// Figma "Button": lg is the full-width 44 px form button, md 40 px, sm the
/// 28 px card button. Radius 8 (6 for sm). Presses scale to 98 %.
class MButton extends StatefulWidget {
  const MButton({
    super.key,
    required this.label,
    this.onPressed,
    this.variant = MButtonVariant.primary,
    this.size = MButtonSize.lg,
    this.icon,
    this.trailingIcon,
    this.loading = false,
    this.expand,
  });

  final String label;
  final VoidCallback? onPressed;
  final MButtonVariant variant;
  final MButtonSize size;
  final IconData? icon;
  final IconData? trailingIcon;
  final bool loading;
  final bool? expand;

  @override
  State<MButton> createState() => _MButtonState();
}

class _MButtonState extends State<MButton> {
  bool _down = false;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    final enabled = widget.onPressed != null && !widget.loading;
    var (bg, fg, border) = switch (widget.variant) {
      MButtonVariant.primary => (m.primary, m.primaryForeground, m.primary),
      MButtonVariant.secondary => (m.secondary, m.secondaryForeground, m.secondary),
      MButtonVariant.outline => (m.background, m.foreground, m.border),
      MButtonVariant.destructive => (m.destructive, Colors.white, m.destructive),
      MButtonVariant.ghost => (Colors.transparent, m.foreground, Colors.transparent),
      MButtonVariant.inverted => (Colors.white, MColors.primary, Colors.white),
    };
    // Figma's disabled form button: muted fill, border, grey label.
    final greyed = !enabled && !widget.loading && widget.variant == MButtonVariant.primary;
    if (greyed) (bg, fg, border) = (m.muted, m.mutedForeground, m.border);
    final height = switch (widget.size) {
      MButtonSize.lg => 44.0,
      MButtonSize.md => 40.0,
      MButtonSize.sm => 28.0,
    };
    final text = switch (widget.size) {
      MButtonSize.sm => MText.xs.copyWith(fontWeight: FontWeight.w500),
      MButtonSize.md => MText.smMedium,
      MButtonSize.lg => MText.mdMedium,
    };
    final radius = widget.size == MButtonSize.sm ? MRadius.md : MRadius.lg;
    final full = widget.expand ?? widget.size == MButtonSize.lg;
    final iconSize = widget.size == MButtonSize.sm ? 14.0 : 16.0;

    return Semantics(
      button: true,
      enabled: enabled,
      child: AnimatedScale(
        scale: _down ? .98 : 1,
        duration: const Duration(milliseconds: 120),
        child: AnimatedOpacity(
          duration: const Duration(milliseconds: 150),
          opacity: enabled || widget.loading || greyed ? 1 : .6,
          child: SizedBox(
            height: height,
            width: full ? double.infinity : null,
            child: Material(
              color: bg,
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(radius),
                side: BorderSide(color: border),
              ),
              clipBehavior: Clip.antiAlias,
              child: InkWell(
                onTap: enabled ? widget.onPressed : null,
                onHighlightChanged: (v) => setState(() => _down = v),
                child: Padding(
                  padding: EdgeInsets.symmetric(horizontal: widget.size == MButtonSize.sm ? 10 : 18),
                  child: Row(
                    mainAxisSize: full ? MainAxisSize.max : MainAxisSize.min,
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      if (widget.loading) ...[
                        SizedBox.square(dimension: 16, child: CircularProgressIndicator(strokeWidth: 2, color: fg)),
                        const SizedBox(width: 8),
                      ] else if (widget.icon != null) ...[
                        Icon(widget.icon, size: iconSize, color: fg),
                        const SizedBox(width: 6),
                      ],
                      Flexible(
                        child: Text(
                          widget.label,
                          style: text.copyWith(color: fg),
                          overflow: TextOverflow.ellipsis,
                          maxLines: 1,
                        ),
                      ),
                      if (widget.trailingIcon != null && !widget.loading) ...[
                        const SizedBox(width: 6),
                        Icon(widget.trailingIcon, size: iconSize, color: fg),
                      ],
                    ],
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

/// Figma "Input field": label (paragraph-md medium), then a 44 px field with
/// the input fill, 1 px border, radius 8 and shadow xs.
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
    this.autofocus = false,
    this.maxLines = 1,
    this.textCapitalization = TextCapitalization.none,
    this.suffix,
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
  final bool autofocus;
  final int maxLines;
  final TextCapitalization textCapitalization;
  final Widget? suffix;

  @override
  State<MInput> createState() => _MInputState();
}

class _MInputState extends State<MInput> {
  late bool _hidden = widget.obscure;
  late final FocusNode _focus = widget.focusNode ?? FocusNode();

  @override
  void initState() {
    super.initState();
    _focus.addListener(_onFocus);
  }

  void _onFocus() => setState(() {});

  @override
  void dispose() {
    _focus.removeListener(_onFocus);
    if (widget.focusNode == null) _focus.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    final hasError = widget.error != null;
    final focused = _focus.hasFocus;
    final multi = widget.maxLines > 1;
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
          height: multi ? null : 44,
          decoration: BoxDecoration(
            color: m.input,
            borderRadius: BorderRadius.circular(MRadius.lg),
            border: Border.all(
              color: hasError ? m.destructive : (focused ? m.primary.withValues(alpha: .5) : m.border),
            ),
            boxShadow: [
              ...MShadows.xs,
              if (focused || hasError)
                BoxShadow(color: hasError ? m.destructive.withValues(alpha: .15) : m.ring, spreadRadius: 4),
            ],
          ),
          padding: EdgeInsets.symmetric(horizontal: 14, vertical: multi ? 10 : 0),
          child: Row(
            crossAxisAlignment: multi ? CrossAxisAlignment.start : CrossAxisAlignment.center,
            children: [
              if (widget.icon != null) ...[
                Icon(widget.icon, size: 20, color: m.mutedForeground),
                const SizedBox(width: 8),
              ],
              Expanded(
                child: TextField(
                  controller: widget.controller,
                  focusNode: _focus,
                  enabled: widget.enabled,
                  autofocus: widget.autofocus,
                  obscureText: _hidden,
                  keyboardType: widget.keyboardType,
                  textInputAction: widget.textInputAction,
                  textCapitalization: widget.textCapitalization,
                  onChanged: widget.onChanged,
                  onSubmitted: widget.onSubmitted,
                  autofillHints: widget.autofillHints,
                  maxLines: widget.maxLines,
                  minLines: multi ? 3 : 1,
                  style: MText.md.copyWith(color: m.foreground),
                  cursorColor: m.primary,
                  decoration: InputDecoration(
                    isCollapsed: true,
                    filled: false,
                    border: InputBorder.none,
                    enabledBorder: InputBorder.none,
                    focusedBorder: InputBorder.none,
                    disabledBorder: InputBorder.none,
                    errorBorder: InputBorder.none,
                    contentPadding: EdgeInsets.zero,
                    hintText: widget.hint,
                    hintStyle: MText.md.copyWith(color: m.mutedForeground),
                  ),
                ),
              ),
              if (widget.suffix != null) widget.suffix!,
              if (widget.obscure)
                GestureDetector(
                  onTap: () => setState(() => _hidden = !_hidden),
                  behavior: HitTestBehavior.opaque,
                  child: Padding(
                    padding: const EdgeInsets.fromLTRB(8, 10, 0, 10),
                    child: Icon(
                      _hidden ? LucideIcons.eye : LucideIcons.eyeOff,
                      size: 18,
                      color: m.mutedForeground,
                      semanticLabel: _hidden ? 'Show password' : 'Hide password',
                    ),
                  ),
                ),
            ],
          ),
        ),
        AnimatedSize(
          duration: const Duration(milliseconds: 150),
          alignment: Alignment.topLeft,
          child: hasError
              ? Padding(
                  padding: const EdgeInsets.only(top: 6),
                  child: Text(widget.error!, style: MText.sm.copyWith(color: m.destructive)),
                )
              : const SizedBox(width: double.infinity),
        ),
      ],
    );
  }
}

/// Figma OTP: six joined digit boxes. The first and last are rounded; the
/// one being typed in gets the focus ring.
class MOtpField extends StatefulWidget {
  const MOtpField({super.key, required this.controller, this.length = 6, this.error = false, this.onCompleted, this.autofocus = true});

  final TextEditingController controller;
  final int length;
  final bool error;
  final ValueChanged<String>? onCompleted;
  final bool autofocus;

  @override
  State<MOtpField> createState() => _MOtpFieldState();
}

class _MOtpFieldState extends State<MOtpField> {
  final _focus = FocusNode();

  @override
  void initState() {
    super.initState();
    widget.controller.addListener(_changed);
    _focus.addListener(_changed);
  }

  void _changed() {
    setState(() {});
    final v = widget.controller.text;
    if (v.length == widget.length) widget.onCompleted?.call(v);
  }

  @override
  void dispose() {
    widget.controller.removeListener(_changed);
    _focus.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    final text = widget.controller.text;
    final active = _focus.hasFocus ? text.length.clamp(0, widget.length - 1) : -1;
    return Semantics(
      label: 'Verification code',
      textField: true,
      child: GestureDetector(
        onTap: () => _focus.requestFocus(),
        child: Stack(
          children: [
            // The real field is invisible; the boxes mirror it.
            Opacity(
              opacity: 0,
              child: SizedBox(
                height: 56,
                child: TextField(
                  controller: widget.controller,
                  focusNode: _focus,
                  autofocus: widget.autofocus,
                  keyboardType: TextInputType.number,
                  autofillHints: const [AutofillHints.oneTimeCode],
                  maxLength: widget.length,
                  showCursor: false,
                  enableInteractiveSelection: false,
                  inputFormatters: [FilteringTextInputFormatter.digitsOnly],
                  decoration: const InputDecoration(counterText: '', border: InputBorder.none),
                ),
              ),
            ),
            Container(
              height: 56,
              decoration: BoxDecoration(
                color: m.input,
                borderRadius: BorderRadius.circular(MRadius.lg),
                border: Border.all(color: widget.error ? m.destructive : m.border),
              ),
              clipBehavior: Clip.antiAlias,
              child: Row(
                children: [
                  for (var i = 0; i < widget.length; i++) ...[
                    if (i > 0) Container(width: 1, color: widget.error ? m.destructive : m.border),
                    Expanded(
                      child: AnimatedContainer(
                        duration: const Duration(milliseconds: 150),
                        alignment: Alignment.center,
                        decoration: BoxDecoration(
                          color: i == active ? m.background : Colors.transparent,
                          border: Border.all(color: i == active ? m.primary.withValues(alpha: .5) : Colors.transparent, width: 1.5),
                        ),
                        child: AnimatedSwitcher(
                          duration: const Duration(milliseconds: 150),
                          transitionBuilder: (c, a) => ScaleTransition(scale: a, child: c),
                          child: Text(
                            i < text.length ? text[i] : '',
                            key: ValueKey('$i${i < text.length ? text[i] : ''}'),
                            style: MText.jakarta(24, 32, FontWeight.w600).copyWith(color: widget.error ? m.destructive : m.foreground),
                          ),
                        ),
                      ),
                    ),
                  ],
                ],
              ),
            ),
          ],
        ),
      ),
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
      decoration: BoxDecoration(color: context.m.muted, borderRadius: BorderRadius.circular(MRadius.lg)),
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
    final m = context.m;
    final chip = Semantics(
      selected: active,
      button: true,
      child: GestureDetector(
        onTap: onTap,
        behavior: HitTestBehavior.opaque,
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 200),
          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 6),
          margin: const EdgeInsets.symmetric(horizontal: 2),
          alignment: Alignment.center,
          decoration: BoxDecoration(
            color: active ? m.accent : Colors.transparent,
            border: Border.all(color: active ? m.border : Colors.transparent),
            borderRadius: BorderRadius.circular(MRadius.md),
          ),
          child: Text(
            label,
            maxLines: 1,
            style: MText.smMedium.copyWith(color: active ? m.accentForeground : m.mutedForeground),
          ),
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
    final m = context.m;
    return Semantics(
      toggled: value,
      label: semanticLabel,
      child: GestureDetector(
        onTap: onChanged == null ? null : () => onChanged!(!value),
        child: Opacity(
          opacity: onChanged == null ? .5 : 1,
          child: AnimatedContainer(
            duration: const Duration(milliseconds: 200),
            width: 46,
            height: 25,
            padding: const EdgeInsets.all(2),
            decoration: BoxDecoration(
              color: value ? m.primary : m.secondary,
              borderRadius: BorderRadius.circular(25),
              border: Border.all(color: value ? m.primary : m.border),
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
      ),
    );
  }
}

/// Figma title row: back chevron, header-sm bold in primary, actions, muted line.
class MPageHeader extends StatelessWidget {
  const MPageHeader({super.key, required this.title, this.subtitle, this.onBack, this.actions = const [], this.leading});

  final String title;
  final String? subtitle;
  final VoidCallback? onBack;
  final List<Widget> actions;
  final Widget? leading;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    return Padding(
      padding: const EdgeInsets.fromLTRB(27, 16, 27, 20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              if (onBack != null)
                Semantics(
                  button: true,
                  label: 'Back',
                  child: GestureDetector(
                    onTap: onBack,
                    behavior: HitTestBehavior.opaque,
                    child: Padding(
                      padding: const EdgeInsets.only(right: 11),
                      child: Icon(LucideIcons.chevronLeft, size: 28, color: m.primary),
                    ),
                  ),
                ),
              if (leading != null) ...[leading!, const SizedBox(width: 10)],
              Expanded(
                child: Text(title, style: MText.hSmBold.copyWith(color: m.primary), maxLines: 1, overflow: TextOverflow.ellipsis),
              ),
              for (final a in actions) ...[const SizedBox(width: 7), a],
            ],
          ),
          if (subtitle != null) ...[
            const SizedBox(height: 8),
            Text(subtitle!, style: MText.sm.copyWith(color: m.mutedForeground)),
          ],
        ],
      ),
    );
  }
}

/// Figma round icon button (search, filter): muted fill, thin border.
class MRoundIconButton extends StatelessWidget {
  const MRoundIconButton({super.key, required this.icon, required this.onTap, required this.label, this.active = false, this.badge = 0});

  final IconData icon;
  final VoidCallback? onTap;
  final String label;
  final bool active;
  final int badge;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    return Semantics(
      button: true,
      label: label,
      child: GestureDetector(
        onTap: onTap,
        child: Stack(
          clipBehavior: Clip.none,
          children: [
            AnimatedContainer(
              duration: const Duration(milliseconds: 150),
              width: 40,
              height: 40,
              decoration: BoxDecoration(
                color: active ? m.primary : m.muted,
                shape: BoxShape.circle,
                border: Border.all(color: active ? m.primary : m.border, width: .6),
              ),
              child: Icon(icon, size: 22, color: active ? m.primaryForeground : m.primary),
            ),
            if (badge > 0)
              Positioned(
                right: -2,
                top: -2,
                child: Container(
                  constraints: const BoxConstraints(minWidth: 18),
                  height: 18,
                  padding: const EdgeInsets.symmetric(horizontal: 5),
                  alignment: Alignment.center,
                  decoration: BoxDecoration(
                    color: m.destructive,
                    borderRadius: BorderRadius.circular(9),
                    border: Border.all(color: m.background, width: 2),
                  ),
                  child: Text(badge > 9 ? '9+' : '$badge', style: MText.xs.copyWith(color: Colors.white, fontSize: 10, height: 1)),
                ),
              ),
          ],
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
    final m = context.m;
    final start = (page - 1).clamp(1, (pages - 2).clamp(1, pages));
    final numbers = [for (var i = 0; i < (pages < 3 ? pages : 3); i++) start + i];
    Widget item(String text, {bool current = false, VoidCallback? onTap, IconData? before, IconData? after}) => GestureDetector(
      onTap: onTap,
      behavior: HitTestBehavior.opaque,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 150),
        height: 40,
        padding: EdgeInsets.symmetric(horizontal: before != null || after != null ? 8 : 14),
        alignment: Alignment.center,
        decoration: BoxDecoration(
          color: current ? m.primary : Colors.transparent,
          borderRadius: BorderRadius.circular(MRadius.md),
          boxShadow: current ? const [BoxShadow(color: Color(0x14000000), offset: Offset(0, 4), blurRadius: 6)] : null,
        ),
        child: Opacity(
          opacity: onTap == null && !current ? .4 : 1,
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              if (before != null) Icon(before, size: 16, color: m.foreground),
              if (before != null) const SizedBox(width: 4),
              Text(text, style: MText.md.copyWith(color: current ? m.primaryForeground : m.foreground)),
              if (after != null) const SizedBox(width: 4),
              if (after != null) Icon(after, size: 16, color: m.foreground),
            ],
          ),
        ),
      ),
    );
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 16),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          item('Back', before: LucideIcons.chevronLeft, onTap: page > 1 ? () => onPage(page - 1) : null),
          const SizedBox(width: 8),
          for (final n in numbers) ...[
            item('$n', current: n == page, onTap: () => onPage(n)),
            const SizedBox(width: 8),
          ],
          item('Next', after: LucideIcons.chevronRight, onTap: page < pages ? () => onPage(page + 1) : null),
        ],
      ),
    );
  }
}

/// Figma empty state: the sad mascot, a muted line and an action.
class MEmptyState extends StatelessWidget {
  const MEmptyState({super.key, required this.title, this.description, this.action, this.mood = MascotMood.sad});

  final String title;
  final String? description;
  final Widget? action;
  final MascotMood mood;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 48, horizontal: 24),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Mascot(height: 72, mood: mood),
          const SizedBox(height: 20),
          Text(title, style: MText.mdSemibold, textAlign: TextAlign.center),
          if (description != null) ...[
            const SizedBox(height: 4),
            Text(description!, style: MText.sm.copyWith(color: m.mutedForeground), textAlign: TextAlign.center),
          ],
          if (action != null) ...[const SizedBox(height: 16), action!],
        ],
      ),
    );
  }
}

/// Destructive alert box (web Alert variant="destructive").
class MErrorAlert extends StatelessWidget {
  const MErrorAlert({super.key, required this.message});

  final String message;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    return Semantics(
      liveRegion: true,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
        decoration: BoxDecoration(
          color: m.destructive.withValues(alpha: .05),
          border: Border.all(color: m.destructive.withValues(alpha: .2)),
          borderRadius: BorderRadius.circular(MRadius.lg),
        ),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Padding(
              padding: const EdgeInsets.only(top: 2),
              child: Icon(LucideIcons.circleAlert, size: 16, color: m.destructive),
            ),
            const SizedBox(width: 10),
            Expanded(child: Text(message, style: MText.sm.copyWith(color: m.destructive))),
          ],
        ),
      ),
    );
  }
}

/// A failed load, with a retry.
class MQueryError extends StatelessWidget {
  const MQueryError({super.key, required this.message, required this.onRetry});

  final String message;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    return Column(
      mainAxisSize: MainAxisSize.min,
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        MErrorAlert(message: message),
        const SizedBox(height: 12),
        Align(
          alignment: Alignment.centerLeft,
          child: MButton(label: 'Try again', variant: MButtonVariant.outline, size: MButtonSize.md, onPressed: onRetry),
        ),
      ],
    );
  }
}

/// Loading placeholder that pulses between muted and secondary.
class MSkeleton extends StatefulWidget {
  const MSkeleton({super.key, this.width, this.height, this.radius = MRadius.lg});

  final double? width;
  final double? height;
  final double radius;

  @override
  State<MSkeleton> createState() => _MSkeletonState();
}

class _MSkeletonState extends State<MSkeleton> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(vsync: this, duration: const Duration(milliseconds: 1400))..repeat(reverse: true);

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    return AnimatedBuilder(
      animation: _c,
      builder: (context, _) => Container(
        width: widget.width,
        height: widget.height,
        decoration: BoxDecoration(
          color: Color.lerp(m.muted, m.secondary, _c.value * .7),
          borderRadius: BorderRadius.circular(widget.radius),
        ),
      ),
    );
  }
}

/// Slides and fades a child in once (web `.rise-in`), optionally after [delay]
/// so lists can stagger.
class MRiseIn extends StatefulWidget {
  const MRiseIn({super.key, required this.child, this.delay = Duration.zero, this.offset = 12});

  final Widget child;
  final Duration delay;
  final double offset;

  @override
  State<MRiseIn> createState() => _MRiseInState();
}

class _MRiseInState extends State<MRiseIn> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(vsync: this, duration: const Duration(milliseconds: 700));
  late final Animation<double> _t = CurvedAnimation(parent: _c, curve: const Cubic(0.16, 1, 0.3, 1));

  @override
  void initState() {
    super.initState();
    if (widget.delay == Duration.zero) {
      _c.forward();
    } else {
      Future.delayed(widget.delay, () {
        if (mounted) _c.forward();
      });
    }
  }

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    if (MediaQuery.maybeDisableAnimationsOf(context) ?? false) return widget.child;
    return AnimatedBuilder(
      animation: _t,
      builder: (context, child) => Opacity(
        opacity: _t.value.clamp(0, 1),
        child: Transform.translate(offset: Offset(0, widget.offset * (1 - _t.value)), child: child),
      ),
      child: widget.child,
    );
  }
}

/// A bordered white card (Figma cards: radius 8, border, shadow xs).
class MCard extends StatelessWidget {
  const MCard({super.key, required this.child, this.padding = const EdgeInsets.all(16), this.onTap, this.color});

  final Widget child;
  final EdgeInsetsGeometry padding;
  final VoidCallback? onTap;
  final Color? color;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    return Material(
      color: color ?? m.card,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(MRadius.lg),
        side: BorderSide(color: m.border),
      ),
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: onTap,
        child: Padding(padding: padding, child: child),
      ),
    );
  }
}

/// Small status chip ("Live", "Archived", "Pending").
class MBadge extends StatelessWidget {
  const MBadge({super.key, required this.label, this.color, this.icon});

  final String label;
  final Color? color;
  final IconData? icon;

  @override
  Widget build(BuildContext context) {
    final c = color ?? context.m.primary;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
      decoration: BoxDecoration(
        color: c.withValues(alpha: .1),
        borderRadius: BorderRadius.circular(999),
        border: Border.all(color: c.withValues(alpha: .2)),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (icon != null) ...[Icon(icon, size: 12, color: c), const SizedBox(width: 4)],
          Text(label, style: MText.xs.copyWith(color: c, fontWeight: FontWeight.w500)),
        ],
      ),
    );
  }
}

// ── Overlays ────────────────────────────────────────────────────────────────

enum MDialogTone { normal, destructive, success }

/// Figma "Alert Dialog": a card over a blurred navy veil, an optional icon
/// before the title, text, then the actions side by side.
Future<T?> showMDialog<T>(
  BuildContext context, {
  required String title,
  String? description,
  IconData? icon,
  MDialogTone tone = MDialogTone.normal,
  Widget? body,
  required List<Widget> Function(BuildContext dialogContext) actions,
  bool dismissible = true,
}) {
  return showGeneralDialog<T>(
    context: context,
    barrierDismissible: dismissible,
    barrierLabel: 'Close',
    barrierColor: Colors.transparent,
    transitionDuration: const Duration(milliseconds: 240),
    pageBuilder: (ctx, _, _) => _MDialog(
      title: title,
      description: description,
      icon: icon,
      tone: tone,
      body: body,
      actions: actions(ctx),
      dismissible: dismissible,
    ),
    transitionBuilder: (ctx, a, _, child) {
      final t = CurvedAnimation(parent: a, curve: const Cubic(0.2, 0.8, 0.2, 1));
      return Stack(
        children: [
          Positioned.fill(
            child: GestureDetector(
              onTap: dismissible ? () => Navigator.of(ctx).pop() : null,
              child: BackdropFilter(
                filter: ImageFilter.blur(sigmaX: 6 * a.value, sigmaY: 6 * a.value),
                child: ColoredBox(color: const Color(0xFF000350).withValues(alpha: .35 * a.value)),
              ),
            ),
          ),
          FadeTransition(
            opacity: a,
            child: ScaleTransition(scale: Tween(begin: .96, end: 1.0).animate(t), child: child),
          ),
        ],
      );
    },
  );
}

class _MDialog extends StatelessWidget {
  const _MDialog({
    required this.title,
    this.description,
    this.icon,
    required this.tone,
    this.body,
    required this.actions,
    required this.dismissible,
  });

  final String title;
  final String? description;
  final IconData? icon;
  final MDialogTone tone;
  final Widget? body;
  final List<Widget> actions;
  final bool dismissible;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    final iconColor = switch (tone) {
      MDialogTone.success => m.success,
      MDialogTone.destructive => m.destructive,
      MDialogTone.normal => m.foreground,
    };
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 375),
          child: Material(
            color: m.card,
            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(MRadius.lg), side: BorderSide(color: m.border)),
            elevation: 0,
            child: Container(
              decoration: BoxDecoration(borderRadius: BorderRadius.circular(MRadius.lg), boxShadow: MShadows.md),
              padding: const EdgeInsets.all(16),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Row(
                    children: [
                      if (icon != null) ...[Icon(icon, size: 20, color: iconColor), const SizedBox(width: 8)],
                      Expanded(child: Text(title, style: MText.mdSemibold)),
                    ],
                  ),
                  if (description != null) ...[
                    const SizedBox(height: 8),
                    Text(description!, style: MText.sm.copyWith(color: m.mutedForeground)),
                  ],
                  if (body != null) ...[const SizedBox(height: 16), body!],
                  const SizedBox(height: 16),
                  Row(
                    children: [
                      for (var i = 0; i < actions.length; i++) ...[
                        if (i > 0) const SizedBox(width: 8),
                        Expanded(child: actions[i]),
                      ],
                    ],
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

/// Figma bottom sheet (sort, edit profile): grab handle, title, content and a
/// footer.
Future<T?> showMSheet<T>(
  BuildContext context, {
  required String title,
  String? description,
  required Widget Function(BuildContext sheetContext) builder,
  Widget Function(BuildContext sheetContext)? footer,
}) {
  return showModalBottomSheet<T>(
    context: context,
    isScrollControlled: true,
    useSafeArea: true,
    barrierColor: const Color(0xFF000350).withValues(alpha: .3),
    sheetAnimationStyle: const AnimationStyle(
      duration: Duration(milliseconds: 320),
      curve: Cubic(0.16, 1, 0.3, 1),
      reverseDuration: Duration(milliseconds: 200),
    ),
    builder: (ctx) {
      final m = ctx.m;
      return Padding(
        padding: EdgeInsets.only(bottom: MediaQuery.viewInsetsOf(ctx).bottom),
        child: ConstrainedBox(
          constraints: BoxConstraints(maxHeight: MediaQuery.sizeOf(ctx).height * .85),
          child: SingleChildScrollView(
            padding: const EdgeInsets.symmetric(horizontal: 16),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                const SizedBox(height: 16),
                Center(
                  child: Container(
                    width: 56,
                    height: 4,
                    decoration: BoxDecoration(color: m.mutedForeground.withValues(alpha: .6), borderRadius: BorderRadius.circular(2)),
                  ),
                ),
                const SizedBox(height: 24),
                Text(title, style: MText.lgSemibold),
                if (description != null) ...[
                  const SizedBox(height: 4),
                  Text(description, style: MText.sm.copyWith(color: m.mutedForeground)),
                ],
                const SizedBox(height: 16),
                builder(ctx),
                if (footer != null) ...[const SizedBox(height: 16), footer(ctx)],
                SizedBox(height: 24 + MediaQuery.paddingOf(ctx).bottom),
              ],
            ),
          ),
        ),
      );
    },
  );
}

/// Shows a short message at the bottom (success or error).
void showMToast(BuildContext context, String message, {bool error = false}) {
  final m = context.m;
  ScaffoldMessenger.of(context)
    ..hideCurrentSnackBar()
    ..showSnackBar(
      SnackBar(
        content: Row(
          children: [
            Icon(error ? LucideIcons.circleAlert : LucideIcons.circleCheck, size: 18, color: error ? m.destructive : m.success),
            const SizedBox(width: 10),
            Expanded(child: Text(message, style: MText.sm.copyWith(color: m.background))),
          ],
        ),
      ),
    );
}
