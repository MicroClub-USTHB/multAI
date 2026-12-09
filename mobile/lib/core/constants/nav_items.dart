import 'package:flutter/widgets.dart';

import '../../l10n/app_localizations.dart';
import '../router/app_routes.dart';
import 'app_icons.dart';

enum NavItem { home, event, gallery, account }

@immutable
class NavItemData {
  final NavItem item;
  final String iconAsset;
  final String activeIconAsset;
  final String route;

  const NavItemData({
    required this.item,
    required this.iconAsset,
    required this.activeIconAsset,
    required this.route,
  });

  /// Resolves the localized tab label for the active navigation pill.
  String localizedLabel(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    switch (item) {
      case NavItem.home:
        return l10n?.navHome ?? 'Home';
      case NavItem.event:
        return l10n?.navEvents ?? 'Events';
      case NavItem.gallery:
        return l10n?.navGallery ?? 'Gallery';
      case NavItem.account:
        return l10n?.navProfile ?? 'Profile';
    }
  }
}

/// Ordered bottom navigation tabs matching the Figma `Nav` bar component:
/// Home → Events → Gallery → Profile.
const List<NavItemData> navItems = [
  NavItemData(
    item: NavItem.home,
    iconAsset: AppIcons.navHome,
    activeIconAsset: AppIcons.navHomeFilled,
    route: AppRoutes.events,
  ),
  NavItemData(
    item: NavItem.event,
    iconAsset: AppIcons.navEvents,
    activeIconAsset: AppIcons.navEvents,
    route: AppRoutes.eventGrid,
  ),
  NavItemData(
    item: NavItem.gallery,
    iconAsset: AppIcons.navGallery,
    activeIconAsset: AppIcons.navGallery,
    route: AppRoutes.gallery,
  ),
  NavItemData(
    item: NavItem.account,
    iconAsset: AppIcons.navProfile,
    activeIconAsset: AppIcons.navProfile,
    route: AppRoutes.account,
  ),
];
