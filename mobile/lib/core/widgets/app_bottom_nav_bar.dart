import 'package:flutter/material.dart';

import '../constants/nav_items.dart';
import '../theme/app_palette.dart';
import '../theme/app_theme_metrics.dart';
import '../theme/app_theme_text_styles.dart';
import 'app_svg_icon.dart';

/// Floating bottom navigation bar redesigned to match the Figma `Nav`
/// component (`Home`, `Events`, `Gallery`, `Profile`).
///
/// Renders a subtle bottom gradient fade behind an elevated rounded pill bar
/// (`context.colors.card` with `context.colors.border` and
/// [AppThemeMetrics.shadowMd]). The active tab smoothly expands into a colored
/// pill (`context.colors.primaryAccent`) with its localized label.
class AppBottomNavBar extends StatelessWidget {
  final int currentIndex;
  final ValueChanged<int> onTap;
  final bool showBottomFade;

  const AppBottomNavBar({
    super.key,
    required this.currentIndex,
    required this.onTap,
    this.showBottomFade = true,
  });

  @override
  Widget build(BuildContext context) {
    final colors = context.colors;
    final safeBottom = MediaQuery.paddingOf(context).bottom;

    return Stack(
      alignment: Alignment.bottomCenter,
      clipBehavior: Clip.none,
      children: [
        if (showBottomFade)
          Positioned(
            left: 0,
            right: 0,
            bottom: 0,
            height: AppThemeMetrics.navFadeHeight + safeBottom,
            child: IgnorePointer(
              child: DecoratedBox(
                decoration: BoxDecoration(
                  gradient: LinearGradient(
                    begin: Alignment.topCenter,
                    end: Alignment.bottomCenter,
                    colors: [
                      colors.background.withValues(alpha: 0.0),
                      colors.background.withValues(alpha: 0.85),
                      colors.background,
                    ],
                    stops: const [0.0, 0.55, 1.0],
                  ),
                ),
              ),
            ),
          ),
        SafeArea(
          top: false,
          child: Padding(
            padding: const EdgeInsets.fromLTRB(
              AppThemeMetrics.spacingMd,
              AppThemeMetrics.spacingSm,
              AppThemeMetrics.spacingMd,
              AppThemeMetrics.spacingMd,
            ),
            child: ConstrainedBox(
              constraints: const BoxConstraints(
                maxWidth: AppThemeMetrics.navBarMaxWidth,
              ),
              child: Container(
                height: AppThemeMetrics.navBarHeight,
                padding: const EdgeInsets.all(AppThemeMetrics.spacingSm),
                decoration: BoxDecoration(
                  color: colors.card,
                  borderRadius: BorderRadius.circular(AppThemeMetrics.radiusXl),
                  border: Border.all(
                    color: colors.border,
                    width: AppThemeMetrics.borderThin,
                  ),
                  boxShadow: AppThemeMetrics.shadowMd,
                ),
                child: Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: List<Widget>.generate(navItems.length, (index) {
                    final item = navItems[index];
                    final isSelected = index == currentIndex;
                    return _FloatingNavPill(
                      item: item,
                      isSelected: isSelected,
                      onTap: () => onTap(index),
                    );
                  }),
                ),
              ),
            ),
          ),
        ),
      ],
    );
  }
}

class _FloatingNavPill extends StatelessWidget {
  final NavItemData item;
  final bool isSelected;
  final VoidCallback onTap;

  const _FloatingNavPill({
    required this.item,
    required this.isSelected,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    final colors = context.colors;
    final label = item.localizedLabel(context);
    final iconColor = isSelected ? colors.onPrimary : colors.primaryAccent;
    final iconAsset = isSelected ? item.activeIconAsset : item.iconAsset;

    final pillDecoration = isSelected
        ? BoxDecoration(
            color: colors.primaryAccent,
            gradient: RadialGradient(
              center: const Alignment(0, -0.85),
              radius: 1.35,
              colors: [
                Color.alphaBlend(
                  colors.onPrimary.withValues(
                    alpha: AppThemeMetrics.opacityNavGlow,
                  ),
                  colors.primaryAccent,
                ),
                colors.primaryAccent,
              ],
            ),
            borderRadius: BorderRadius.circular(AppThemeMetrics.radiusLg),
            boxShadow: AppThemeMetrics.navActiveShadow,
          )
        : BoxDecoration(
            color: Colors.transparent,
            borderRadius: BorderRadius.circular(AppThemeMetrics.radiusLg),
          );

    return Flexible(
      flex: isSelected ? 1 : 0,
      fit: FlexFit.loose,
      child: Semantics(
        button: true,
        selected: isSelected,
        label: label,
        child: Tooltip(
          message: label,
          child: Material(
            color: Colors.transparent,
            borderRadius: BorderRadius.circular(AppThemeMetrics.radiusLg),
            child: InkWell(
              onTap: onTap,
              borderRadius: BorderRadius.circular(AppThemeMetrics.radiusLg),
              splashColor: colors.primaryAccent.withValues(
                alpha: AppThemeMetrics.opacityPressed,
              ),
              highlightColor: colors.primaryAccent.withValues(
                alpha: AppThemeMetrics.opacityHover,
              ),
              child: AnimatedContainer(
                duration: AppThemeMetrics.durationMedium,
                curve: AppThemeMetrics.curveEmphasized,
                height: AppThemeMetrics.navPillHeight,
                padding: EdgeInsets.symmetric(
                  horizontal: isSelected
                      ? AppThemeMetrics.spacingMd
                      : AppThemeMetrics.spacingSm,
                ),
                decoration: pillDecoration,
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    AppSvgIcon(
                      iconAsset,
                      size: AppThemeMetrics.iconLg,
                      color: iconColor,
                    ),
                    if (isSelected)
                      Flexible(
                        child: Padding(
                          padding: const EdgeInsetsDirectional.only(
                            start: AppThemeMetrics.spacingSm,
                          ),
                          child: Text(
                            label,
                            maxLines: 1,
                            softWrap: false,
                            overflow: TextOverflow.ellipsis,
                            style: AppThemeTextStyles.paragraphSmMedium(
                              color: colors.onPrimary,
                            ),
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
