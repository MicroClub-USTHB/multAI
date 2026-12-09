import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../../../../../../core/theme/app_palette.dart';
import '../../../../../../core/theme/app_theme_metrics.dart';
import '../../../../../../core/theme/app_theme_text_styles.dart';

/// 6-digit connected segmented OTP input matching the Figma `OTP Screens`
/// design (Empty, Active with focus ring, Filled, and Error states).
class OtpCodeInput extends StatefulWidget {
  static const int codeLength = 6;

  final TextEditingController controller;
  final FocusNode? focusNode;
  final bool hasError;
  final bool enabled;
  final bool autofocus;
  final ValueChanged<String>? onChanged;
  final ValueChanged<String>? onCompleted;

  const OtpCodeInput({
    super.key,
    required this.controller,
    this.focusNode,
    this.hasError = false,
    this.enabled = true,
    this.autofocus = false,
    this.onChanged,
    this.onCompleted,
  });

  @override
  State<OtpCodeInput> createState() => _OtpCodeInputState();
}

class _OtpCodeInputState extends State<OtpCodeInput> {
  FocusNode? _internalFocusNode;
  FocusNode get _focusNode => widget.focusNode ?? _internalFocusNode!;

  @override
  void initState() {
    super.initState();
    if (widget.focusNode == null) {
      _internalFocusNode = FocusNode();
    }
    _focusNode.addListener(_onStateChanged);
    widget.controller.addListener(_onStateChanged);
  }

  @override
  void didUpdateWidget(covariant OtpCodeInput oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.focusNode != widget.focusNode) {
      (oldWidget.focusNode ?? _internalFocusNode)?.removeListener(
        _onStateChanged,
      );
      if (widget.focusNode == null && _internalFocusNode == null) {
        _internalFocusNode = FocusNode();
      } else if (widget.focusNode != null && _internalFocusNode != null) {
        _internalFocusNode!.dispose();
        _internalFocusNode = null;
      }
      _focusNode.addListener(_onStateChanged);
    }
    if (oldWidget.controller != widget.controller) {
      oldWidget.controller.removeListener(_onStateChanged);
      widget.controller.addListener(_onStateChanged);
    }
  }

  @override
  void dispose() {
    _focusNode.removeListener(_onStateChanged);
    widget.controller.removeListener(_onStateChanged);
    _internalFocusNode?.dispose();
    super.dispose();
  }

  void _onStateChanged() {
    if (mounted) setState(() {});
  }

  BorderRadius _cellRadius(int index) {
    const outer = Radius.circular(AppThemeMetrics.radiusLg);
    if (index == 0) {
      return const BorderRadius.horizontal(left: outer);
    }
    if (index == OtpCodeInput.codeLength - 1) {
      return const BorderRadius.horizontal(right: outer);
    }
    return BorderRadius.zero;
  }

  @override
  Widget build(BuildContext context) {
    final colors = context.colors;
    final code = widget.controller.text;
    final isFocused = _focusNode.hasFocus && widget.enabled;
    final activeIndex = code.length.clamp(0, OtpCodeInput.codeLength - 1);
    final showActiveRing = isFocused && !widget.hasError;
    final strokeColor = widget.hasError ? colors.error : colors.border;
    const ring = AppThemeMetrics.otpActiveRingWidth;
    const totalHeight = AppThemeMetrics.otpCellHeight + ring * 2;

    return Directionality(
      textDirection: TextDirection.ltr,
      child: SizedBox(
        height: totalHeight,
        child: LayoutBuilder(
          builder: (context, constraints) {
            final cellWidth = constraints.maxWidth / OtpCodeInput.codeLength;

            return Stack(
              clipBehavior: Clip.none,
              children: [
                // Base connected 6-cell segmented strip.
                Positioned.fill(
                  top: ring,
                  bottom: ring,
                  child: IgnorePointer(
                    child: Row(
                      children: List.generate(OtpCodeInput.codeLength, (index) {
                        final digit = index < code.length ? code[index] : '';
                        final borderSide = BorderSide(
                          color: strokeColor,
                          width: AppThemeMetrics.borderThick,
                        );
                        return Expanded(
                          child: AnimatedContainer(
                            duration: AppThemeMetrics.durationFast,
                            curve: AppThemeMetrics.curveStandard,
                            alignment: Alignment.center,
                            decoration: BoxDecoration(
                              color: colors.inputFill,
                              borderRadius: _cellRadius(index),
                              border: Border(
                                top: borderSide,
                                bottom: borderSide,
                                right: borderSide,
                                left: index == 0 ? borderSide : BorderSide.none,
                              ),
                            ),
                            child: Text(
                              digit,
                              style: AppThemeTextStyles.paragraphXlSemiBold(
                                color: colors.primaryAccent,
                              ),
                            ),
                          ),
                        );
                      }),
                    ),
                  ),
                ),

                // Elevated active cell overlay with Figma secondary halo &
                // primary focus stroke.
                if (showActiveRing)
                  Positioned(
                    left: activeIndex * cellWidth,
                    top: 0,
                    bottom: 0,
                    width: cellWidth,
                    child: IgnorePointer(
                      child: Container(
                        padding: const EdgeInsets.all(ring),
                        decoration: BoxDecoration(
                          color: colors.secondary,
                          borderRadius: _cellRadius(activeIndex),
                        ),
                        child: Container(
                          alignment: Alignment.center,
                          decoration: BoxDecoration(
                            color: colors.inputFill,
                            borderRadius: _cellRadius(activeIndex),
                            border: Border.all(
                              color: colors.primaryAccent,
                              width: AppThemeMetrics.borderThick,
                            ),
                          ),
                          child: activeIndex < code.length
                              ? Text(
                                  code[activeIndex],
                                  style: AppThemeTextStyles.paragraphXlSemiBold(
                                    color: colors.primaryAccent,
                                  ),
                                )
                              : Container(
                                  width: AppThemeMetrics.borderFocus,
                                  height: AppThemeMetrics.iconLg,
                                  decoration: BoxDecoration(
                                    color: colors.primaryAccent,
                                    borderRadius: BorderRadius.circular(
                                      AppThemeMetrics.radiusPill,
                                    ),
                                  ),
                                ),
                        ),
                      ),
                    ),
                  ),

                // Transparent full-area TextFormField capturing taps, paste,
                // SMS/email autofill, and numeric keyboard input.
                Positioned.fill(
                  child: Opacity(
                    opacity: 0,
                    child: TextFormField(
                      controller: widget.controller,
                      focusNode: _focusNode,
                      enabled: widget.enabled,
                      autofocus: widget.autofocus,
                      keyboardType: TextInputType.number,
                      textInputAction: TextInputAction.done,
                      autocorrect: false,
                      enableSuggestions: false,
                      showCursor: false,
                      enableInteractiveSelection: false,
                      autofillHints: const [AutofillHints.oneTimeCode],
                      inputFormatters: [
                        FilteringTextInputFormatter.digitsOnly,
                        LengthLimitingTextInputFormatter(
                          OtpCodeInput.codeLength,
                        ),
                      ],
                      decoration: const InputDecoration(
                        border: InputBorder.none,
                        enabledBorder: InputBorder.none,
                        focusedBorder: InputBorder.none,
                        errorBorder: InputBorder.none,
                        focusedErrorBorder: InputBorder.none,
                        disabledBorder: InputBorder.none,
                        filled: false,
                        contentPadding: EdgeInsets.zero,
                      ),
                      onChanged: (value) {
                        widget.onChanged?.call(value);
                        if (value.length == OtpCodeInput.codeLength) {
                          widget.onCompleted?.call(value);
                        }
                      },
                    ),
                  ),
                ),
              ],
            );
          },
        ),
      ),
    );
  }
}
