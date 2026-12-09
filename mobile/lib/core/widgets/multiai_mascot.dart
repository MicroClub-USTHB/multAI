import 'package:flutter/material.dart';

import '../constants/app_icons.dart';
import '../constants/images.dart';
import '../theme/app_palette.dart';
import '../theme/app_theme_metrics.dart';
import 'app_svg_icon.dart';

/// Available visual expressions & poses for the MultiAI cloud mascot, mapped
/// directly to the Figma `Logo avatar variations` and `Animations` sections.
enum MascotPose {
  neutral,
  lookLeft,
  lookRight,
  lookUp,
  lookDown,
  sad,
  mask,
  shadow,
  glasses,
}

extension MascotPoseAsset on MascotPose {
  String get assetPath {
    switch (this) {
      case MascotPose.neutral:
        return AppImages.mascotDefault;
      case MascotPose.lookLeft:
        return AppImages.mascotLookLeft;
      case MascotPose.lookRight:
        return AppImages.mascotLookRight;
      case MascotPose.lookUp:
        return AppImages.mascotLookUp;
      case MascotPose.lookDown:
        return AppImages.mascotLookDown;
      case MascotPose.sad:
        return AppImages.mascotSad;
      case MascotPose.mask:
        return AppImages.mascotMask;
      case MascotPose.shadow:
        return AppImages.mascotShadow;
      case MascotPose.glasses:
        return AppImages.mascotGlasses;
    }
  }
}

/// Optional decorative accents positioned around the mascot in Figma screens.
enum MascotDecoration {
  none,
  sparkles,
  questionMarks,
}

/// Reusable animated MultiAI cloud mascot widget.
///
/// Smoothly crossfades between [MascotPose] states (for example transitioning
/// from [MascotPose.neutral] to [MascotPose.lookDown] when the user focuses an
/// auth input field). Optionally renders Figma accents via [decoration] and a
/// subtle idle floating animation when [floatAnimation] is `true`.
class MultiAiMascot extends StatefulWidget {
  final MascotPose pose;
  final double size;
  final MascotDecoration decoration;
  final bool floatAnimation;
  final String semanticsLabel;

  const MultiAiMascot({
    super.key,
    this.pose = MascotPose.neutral,
    this.size = AppThemeMetrics.mascotSizeMd,
    this.decoration = MascotDecoration.none,
    this.floatAnimation = false,
    this.semanticsLabel = 'MultiAI mascot',
  });

  @override
  State<MultiAiMascot> createState() => _MultiAiMascotState();
}

class _MultiAiMascotState extends State<MultiAiMascot>
    with SingleTickerProviderStateMixin {
  AnimationController? _floatController;
  Animation<double>? _floatOffset;

  @override
  void initState() {
    super.initState();
    _syncFloatController();
  }

  @override
  void didUpdateWidget(covariant MultiAiMascot oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.floatAnimation != widget.floatAnimation) {
      _syncFloatController();
    }
  }

  void _syncFloatController() {
    if (widget.floatAnimation) {
      _floatController ??= AnimationController(
        vsync: this,
        duration: AppThemeMetrics.durationSlow * 4,
      );
      _floatOffset = Tween<double>(
        begin: -AppThemeMetrics.spacingXs,
        end: AppThemeMetrics.spacingXs,
      ).animate(
        CurvedAnimation(
          parent: _floatController!,
          curve: AppThemeMetrics.curveStandard,
        ),
      );
      _floatController!.repeat(reverse: true);
    } else {
      _floatController?.stop();
      _floatController?.dispose();
      _floatController = null;
      _floatOffset = null;
    }
  }

  @override
  void dispose() {
    _floatController?.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final width = widget.size;
    final height = widget.size / AppThemeMetrics.mascotAspectRatio;

    Widget mascotImage = SizedBox(
      width: width,
      height: height,
      child: AnimatedSwitcher(
        duration: AppThemeMetrics.durationFast,
        switchInCurve: AppThemeMetrics.curveEmphasized,
        switchOutCurve: AppThemeMetrics.curveStandard,
        child: Image.asset(
          widget.pose.assetPath,
          key: ValueKey<MascotPose>(widget.pose),
          width: width,
          height: height,
          fit: BoxFit.contain,
          filterQuality: FilterQuality.medium,
        ),
      ),
    );

    if (widget.decoration != MascotDecoration.none) {
      mascotImage = _MascotWithDecoration(
        decoration: widget.decoration,
        mascotSize: widget.size,
        child: mascotImage,
      );
    }

    if (_floatOffset != null) {
      mascotImage = AnimatedBuilder(
        animation: _floatOffset!,
        builder: (context, child) => Transform.translate(
          offset: Offset(0, _floatOffset!.value),
          child: child,
        ),
        child: mascotImage,
      );
    }

    return Semantics(
      image: true,
      label: widget.semanticsLabel,
      child: mascotImage,
    );
  }
}

class _MascotWithDecoration extends StatelessWidget {
  final MascotDecoration decoration;
  final double mascotSize;
  final Widget child;

  const _MascotWithDecoration({
    required this.decoration,
    required this.mascotSize,
    required this.child,
  });

  @override
  Widget build(BuildContext context) {
    final accentColor = context.colors.primaryAccent;
    final scale = mascotSize / AppThemeMetrics.mascotSizeLg;

    switch (decoration) {
      case MascotDecoration.none:
        return child;
      case MascotDecoration.sparkles:
        return Stack(
          clipBehavior: Clip.none,
          children: [
            child,
            Positioned(
              top: -AppThemeMetrics.spacingSm * scale,
              right: -AppThemeMetrics.spacingSm * scale,
              child: Row(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.end,
                children: [
                  AppSvgIcon(
                    AppIcons.sparkleLeft,
                    width: 17 * scale,
                    height: 25 * scale,
                    color: accentColor,
                  ),
                  SizedBox(width: AppThemeMetrics.spacingXs * scale),
                  Padding(
                    padding: EdgeInsets.only(
                      top: AppThemeMetrics.spacingSmMd * scale,
                    ),
                    child: AppSvgIcon(
                      AppIcons.sparkleRight,
                      width: 18 * scale,
                      height: 25 * scale,
                      color: accentColor,
                    ),
                  ),
                ],
              ),
            ),
          ],
        );
      case MascotDecoration.questionMarks:
        return Stack(
          clipBehavior: Clip.none,
          children: [
            child,
            Positioned(
              top: 0,
              right: -AppThemeMetrics.spacingLg * scale,
              child: AppSvgIcon(
                AppIcons.questionMarks,
                width: 46 * scale,
                height: 53 * scale,
                color: accentColor,
              ),
            ),
          ],
        );
    }
  }
}
